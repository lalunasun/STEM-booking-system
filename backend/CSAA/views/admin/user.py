import hashlib
import json
import secrets
from datetime import timedelta
from urllib.parse import quote

from django.conf import settings
from django.core.mail import send_mail
from django.db.models import Q
from django.db import transaction
from django.utils import timezone
from rest_framework.decorators import api_view, authentication_classes

from CSAA import utils
from CSAA.auth.authentication import AdminOrTeacherTokenAuthtication, AdminTokenAuthtication
from CSAA.handler import APIResponse
from CSAA.models import OpLog, PasswordResetToken, User
from CSAA.serializers import UserSerializer, LoginLogSerializer
from CSAA.utils import md5value


# 生成登录日志
def make_login_log(request):
    try:
        username = request.data['username']
        data = {
            "username": username,
            "ip": utils.get_ip(request),
            "ua": utils.get_ua(request)
        }
        # 存入数据库
        serializer = LoginLogSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
        else:
            print(serializer.errors)
    except Exception as e:
        print(e)


# 管理员登录
@api_view(['POST'])  # 装饰器，只接受post请求
def admin_login(request):
    print("admin login")
    username = str(request.data.get('username') or '').strip()
    password = utils.md5value(str(request.data.get('password') or ''))
    users = User.objects.filter(
        Q(username__iexact=username) | Q(email__iexact=username),
        password=password,
        role__in=['0', '2'],
        status='0',
    )
    if len(users) > 0:
        user = users[0]
        data = {
            'username': user.username,
            'password': password,
            'admin_token': md5value(username)  # 生成token令牌
        }
        # 存入登录日志
        serializer = UserSerializer(user, data=data)
        if serializer.is_valid():
            serializer.save()
            make_login_log(request)
            return APIResponse(code=0, msg='登录成功', data=serializer.data)
        else:
            print(serializer.errors)
    return APIResponse(code=1, msg='用户名或密码错误')


def _reset_token_hash(token):
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


@api_view(['POST'])
def request_password_reset(request):
    if not settings.PASSWORD_RESET_ENABLED:
        return APIResponse(code=1, msg='Password recovery is not enabled. Contact an administrator.')

    identifier = str(request.data.get('identifier') or '').strip()
    generic_message = 'If the account has a recovery email, a reset link has been sent.'
    if not identifier:
        return APIResponse(code=1, msg='Enter an account or recovery email')

    user = User.objects.filter(
        Q(username__iexact=identifier) | Q(email__iexact=identifier),
        role__in=['0', '2'],
        status='0',
    ).order_by('id').first()
    if not user:
        return APIResponse(code=0, msg=generic_message)
    if not user.email:
        if settings.DEBUG:
            return APIResponse(code=1, msg='This account has no recovery email. Ask an administrator to add one.')
        return APIResponse(code=0, msg=generic_message)

    now = timezone.now()
    recent_requests = PasswordResetToken.objects.filter(
        user=user,
        created_at__gte=now - timedelta(minutes=5),
    ).count()
    if recent_requests >= 3:
        return APIResponse(code=0, msg=generic_message)

    raw_token = secrets.token_urlsafe(32)
    expires_at = now + timedelta(minutes=settings.PASSWORD_RESET_TIMEOUT_MINUTES)
    PasswordResetToken.objects.filter(user=user, used_at__isnull=True).update(used_at=now)
    PasswordResetToken.objects.create(
        user=user,
        token_hash=_reset_token_hash(raw_token),
        expires_at=expires_at,
        request_ip=utils.get_ip(request) or '',
    )
    reset_url = request.build_absolute_uri(f'/adminLogin?reset_token={quote(raw_token)}')
    send_mail(
        'CSAA password reset',
        (
            f'Use this link to reset your CSAA staff password:\n\n{reset_url}\n\n'
            f'This link expires in {settings.PASSWORD_RESET_TIMEOUT_MINUTES} minutes and can only be used once.'
        ),
        settings.DEFAULT_FROM_EMAIL,
        [user.email],
        fail_silently=False,
    )

    data = None
    if settings.DEBUG:
        data = {
            'reset_url': reset_url,
            'recovery_email': user.email,
        }
    return APIResponse(code=0, msg=generic_message, data=data)


@api_view(['POST'])
@transaction.atomic
def reset_password(request):
    if not settings.PASSWORD_RESET_ENABLED:
        return APIResponse(code=1, msg='Password recovery is not enabled. Contact an administrator.')

    raw_token = str(request.data.get('token') or '').strip()
    new_password = str(request.data.get('new_password') or '')
    confirm_password = str(request.data.get('confirm_password') or '')
    if not raw_token or not new_password or not confirm_password:
        return APIResponse(code=1, msg='All password fields are required')
    if new_password != confirm_password:
        return APIResponse(code=1, msg='New passwords do not match')
    if len(new_password) < 8:
        return APIResponse(code=1, msg='New password must be at least 8 characters')

    reset_record = PasswordResetToken.objects.select_for_update().select_related('user').filter(
        token_hash=_reset_token_hash(raw_token),
    ).first()
    now = timezone.now()
    if not reset_record or reset_record.used_at or reset_record.expires_at <= now:
        return APIResponse(code=1, msg='This reset link is invalid or has expired')

    user = reset_record.user
    user.password = utils.md5value(new_password)
    user.admin_token = None
    user.token = None
    user.save(update_fields=['password', 'admin_token', 'token'])
    reset_record.used_at = now
    reset_record.save(update_fields=['used_at'])
    PasswordResetToken.objects.filter(
        user=user,
        used_at__isnull=True,
    ).exclude(pk=reset_record.pk).update(used_at=now)
    return APIResponse(
        code=0,
        msg='Password reset successfully',
        data={'username': user.username},
    )


# 获取用户信息
@api_view(['GET'])
def info(request):
    if request.method == 'GET':
        pk = request.GET.get('id', -1)
        user = User.objects.get(pk=pk)
        serializer = UserSerializer(user)
        return APIResponse(code=0, msg='查询成功', data=serializer.data)


# 关键字查询用户信息
@api_view(['GET'])
def list_api(request):
    if request.method == 'GET':
        keyword = request.GET.get("keyword", '').strip()
        users = User.objects.prefetch_related('parent_child').all()
        if keyword:
            filters = (
                Q(username__icontains=keyword)
                | Q(nickname__icontains=keyword)
                | Q(mobile__icontains=keyword)
                | Q(email__icontains=keyword)
            )
            if keyword.isdigit():
                filters |= Q(id=int(keyword))
            users = users.filter(filters)
        users = users.order_by('-create_time')
        serializer = UserSerializer(users, many=True)
        rows = []
        for user, serialized in zip(users, serializer.data):
            row = dict(serialized)
            row['linked_children'] = [child.name for child in user.parent_child.all()]
            rows.append(row)
        return APIResponse(code=0, msg='查询成功', data=rows)


# 创建账号
@api_view(['POST'])  # 装饰器，只接受post请求
@authentication_classes([AdminTokenAuthtication])  # 管理员身份认证
def create(request):
    if not request.data.get('username', None) or not request.data.get('password', None):
        return APIResponse(code=1, msg='用户名或密码不能为空')
    users = User.objects.filter(username=request.data['username'])
    if len(users) > 0:
        return APIResponse(code=1, msg='该用户名已存在')

    data = request.data.copy()
    data.update({'password': utils.md5value(request.data['password'])})  # 密码加密
    serializer = UserSerializer(data=data)
    if serializer.is_valid():
        serializer.save()
        return APIResponse(code=0, msg='创建成功', data=serializer.data)
    else:
        print(serializer.errors)

    return APIResponse(code=1, msg='创建失败')


# 修改用户信息
@api_view(['POST'])  # post请求
@authentication_classes([AdminTokenAuthtication])  # 管理员身份验证
def update(request):
    try:
        pk = request.GET.get('id', -1)
        user = User.objects.get(pk=pk)
    except User.DoesNotExist:
        return APIResponse(code=1, msg='用户不存在')

    # 删除用户名和密码，因为他们只读，不能传入修改
    data = request.data.copy()
    if 'username' in data.keys():
        del data['username']
    if 'password' in data.keys():
        del data['password']

    # 传入数据修改，保存数据库
    serializer = UserSerializer(user, data=data)
    if serializer.is_valid():
        serializer.save()
        return APIResponse(code=0, msg='更新成功', data=serializer.data)
    else:
        print(serializer.errors)
    return APIResponse(code=1, msg='更新失败')


# 修改密码
@api_view(['POST'])
@authentication_classes([AdminTokenAuthtication])
def updatePwd(request):
    try:
        pk = request.GET.get('id', -1)
        user = User.objects.get(pk=pk)
    except User.DoesNotExist:
        return APIResponse(code=1, msg='用户不存在')

    # 获取数据
    password = request.data.get('password', None)
    newPassword1 = request.data.get('newPassword1', None)
    newPassword2 = request.data.get('newPassword2', None)

    # 数据判断
    if not password or not newPassword1 or not newPassword2:
        return APIResponse(code=1, msg='不能为空')
    if user.password != utils.md5value(password):
        return APIResponse(code=1, msg='原密码不正确')
    if newPassword1 != newPassword2:
        return APIResponse(code=1, msg='两次密码不一致')

    # 加密新密码，存入数据库
    data = request.data.copy()
    data.update({'password': utils.md5value(newPassword1)})
    serializer = UserSerializer(user, data=data)
    if serializer.is_valid():
        serializer.save()
        return APIResponse(code=0, msg='更新成功', data=serializer.data)
    else:
        print(serializer.errors)

    return APIResponse(code=1, msg='更新失败')


@api_view(['POST'])
@authentication_classes([AdminTokenAuthtication])
@transaction.atomic
def reset_parent_password(request):
    user_id = request.data.get('user_id')
    new_password = str(request.data.get('new_password') or '')
    confirm_password = str(request.data.get('confirm_password') or '')

    try:
        parent = User.objects.select_for_update().prefetch_related('parent_child').get(pk=user_id)
    except (User.DoesNotExist, TypeError, ValueError):
        return APIResponse(code=1, msg='Parent account not found')

    if parent.role != '1':
        return APIResponse(code=1, msg='Only parent passwords can be reset here')
    if not new_password or not confirm_password:
        return APIResponse(code=1, msg='Both password fields are required')
    if new_password != confirm_password:
        return APIResponse(code=1, msg='Passwords do not match')
    if len(new_password) < 4:
        return APIResponse(code=1, msg='Password must be at least 4 characters')
    if parent.password == utils.md5value(new_password):
        return APIResponse(code=1, msg='New password must be different')

    children = [child.name for child in parent.parent_child.all()]
    parent.password = utils.md5value(new_password)
    parent.token = None
    parent.save(update_fields=['password', 'token'])

    audit_data = {
        'target_user_id': parent.id,
        'target_username': parent.username,
        'children': children,
        'actor_id': request.user.id,
        'actor_username': request.user.username,
    }
    OpLog.objects.create(
        re_ip=utils.get_ip(request),
        re_url='parent_password_reset',
        re_method='EVENT',
        re_content=json.dumps(audit_data, ensure_ascii=True)[:200],
    )
    return APIResponse(
        code=0,
        msg='Parent password reset successfully',
        data={'username': parent.username, 'children': children},
    )


@api_view(['POST'])
@authentication_classes([AdminTokenAuthtication])
@transaction.atomic
def reset_parent_passwords(request):
    raw_ids = request.data.get('user_ids') or []
    if isinstance(raw_ids, str):
        raw_ids = [value for value in raw_ids.split(',') if value]
    try:
        user_ids = list(dict.fromkeys(int(value) for value in raw_ids))
    except (TypeError, ValueError):
        return APIResponse(code=1, msg='Invalid parent selection')

    new_password = str(request.data.get('new_password') or '')
    confirm_password = str(request.data.get('confirm_password') or '')
    if not user_ids:
        return APIResponse(code=1, msg='Select at least one parent')
    if not new_password or new_password != confirm_password:
        return APIResponse(code=1, msg='Passwords do not match')
    if len(new_password) < 4:
        return APIResponse(code=1, msg='Password must be at least 4 characters')

    parents = list(User.objects.select_for_update().filter(id__in=user_ids).order_by('id'))
    if len(parents) != len(user_ids) or any(parent.role != '1' for parent in parents):
        return APIResponse(code=1, msg='Selection must contain parent accounts only')

    password_hash = utils.md5value(new_password)
    changed = []
    for parent in parents:
        parent.password = password_hash
        parent.token = None
        parent.save(update_fields=['password', 'token'])
        changed.append({'id': parent.id, 'username': parent.username})

    OpLog.objects.create(
        re_ip=utils.get_ip(request),
        re_url='parent_password_bulk_reset',
        re_method='EVENT',
        re_content=json.dumps({
            'targets': changed,
            'actor_id': request.user.id,
            'actor_username': request.user.username,
        }, ensure_ascii=True)[:200],
    )
    return APIResponse(
        code=0,
        msg=f'{len(changed)} parent passwords reset successfully',
        data={'count': len(changed), 'users': changed},
    )


@api_view(['POST'])
@authentication_classes([AdminOrTeacherTokenAuthtication])
def change_own_password(request):
    user = request.user
    current_password = str(request.data.get('current_password') or '')
    new_password = str(request.data.get('new_password') or '')
    confirm_password = str(request.data.get('confirm_password') or '')

    if not current_password or not new_password or not confirm_password:
        return APIResponse(code=1, msg='All password fields are required')
    if user.password != utils.md5value(current_password):
        return APIResponse(code=1, msg='Current password is incorrect')
    if new_password != confirm_password:
        return APIResponse(code=1, msg='New passwords do not match')
    if len(new_password) < 8:
        return APIResponse(code=1, msg='New password must be at least 8 characters')
    if current_password == new_password:
        return APIResponse(code=1, msg='New password must be different')

    user.password = utils.md5value(new_password)
    user.save(update_fields=['password'])
    return APIResponse(code=0, msg='Password changed successfully')


# 删除用户信息
@api_view(['POST'])
@authentication_classes([AdminTokenAuthtication])
def delete(request):
    try:
        ids = request.GET.get('ids')
        ids_arr = ids.split(',')
        User.objects.filter(id__in=ids_arr).delete()
    except User.DoesNotExist:
        return APIResponse(code=1, msg='用户不存在')

    return APIResponse(code=0, msg='删除成功')
