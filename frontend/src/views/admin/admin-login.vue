<template>
  <div id="userLayout">
    <div class="user-layout-header">
      <img class="logo" :src="logoImage" alt="">
      <span>CSAA Manage System</span>
    </div>
    <div class="main-container">
      <div class="main">
        <div class="main_right">
          <h2 class="sys_title">Admin Login</h2>
          <a-form ref="myform" layout="vertical" :model="data.loginForm" :rules="data.rules" :hideRequiredMark="true">
            <a-form-item name="username" label="Account or email" :colon="false">
              <a-input size="large" placeholder="Enter your account or email" v-model:value="data.loginForm.username"
                @pressEnter="handleSubmit">
                <a-icon slot="prefix" type="user" />
              </a-input>
            </a-form-item>
            <a-form-item name="password" label="Password" :colon="false">
              <a-input-password size="large" placeholder="Enter your Password" v-model:value="data.loginForm.password"
                @pressEnter="handleSubmit">
                <a-icon slot="prefix" type="lock" />
              </a-input-password>
            </a-form-item>
            <div v-if="passwordRecoveryEnabled" class="forgot-row">
              <a @click="openForgotPassword">Forgot password?</a>
            </div>
            <a-form-item style="padding-top: 24px">
              <a-button class="login-button" type="primary" :loading="loginBtn" size="large" block @click="handleSubmit">
                Login
              </a-button>
            </a-form-item>
          </a-form>
          <div class="error-tip"></div>
        </div>
      </div>

    </div>
    <footer class="footer">
      <div class="copyright">
        <span></span>
      </div>
    </footer>

    <a-modal
      v-if="passwordRecoveryEnabled"
      v-model:visible="forgot.visible"
      title="Reset password"
      ok-text="Send reset link"
      :confirm-loading="forgot.loading"
      @ok="requestResetLink"
      @cancel="closeForgotPassword"
    >
      <a-alert
        type="info"
        show-icon
        message="Enter your staff account or verified recovery email."
        class="reset-alert"
      />
      <a-form layout="vertical">
        <a-form-item label="Account or recovery email" required>
          <a-input
            v-model:value="forgot.identifier"
            placeholder="Account or email"
            autocomplete="username"
            @pressEnter="requestResetLink"
          />
        </a-form-item>
      </a-form>
      <a-alert
        v-if="forgot.resetUrl"
        type="success"
        show-icon
        message="Local test email created"
        description="In production this link is sent only to the verified recovery email."
        class="reset-alert"
      />
      <a v-if="forgot.resetUrl" class="local-reset-link" :href="forgot.resetUrl">
        Open local reset link
      </a>
    </a-modal>

    <a-modal
      v-if="passwordRecoveryEnabled"
      v-model:visible="reset.visible"
      title="Choose a new password"
      ok-text="Reset password"
      :confirm-loading="reset.loading"
      :closable="false"
      :mask-closable="false"
      @ok="saveResetPassword"
      @cancel="cancelResetPassword"
    >
      <a-form layout="vertical">
        <a-form-item label="New password" required extra="Use at least 8 characters.">
          <a-input-password v-model:value="reset.newPassword" autocomplete="new-password" />
        </a-form-item>
        <a-form-item label="Confirm new password" required>
          <a-input-password v-model:value="reset.confirmPassword" autocomplete="new-password" />
        </a-form-item>
      </a-form>
    </a-modal>
  </div>
</template>

<script setup lang="ts">
import { useUserStore } from '/@/store';
import { requestPasswordResetApi, resetPasswordApi } from '/@/api/admin/user';
import logoImage from '/@/assets/images/k-logo.png';

const router = useRouter();
const route = useRoute();
const userStore = useUserStore();

import { message } from "ant-design-vue";

const myform = ref()

const loginBtn = ref<Boolean>(false)
const checked = ref<Boolean>(false)
const passwordRecoveryEnabled = import.meta.env.VITE_PASSWORD_RESET_ENABLED === 'true'
const forgot = reactive({
  visible: false,
  loading: false,
  identifier: '',
  resetUrl: '',
})
const reset = reactive({
  visible: false,
  loading: false,
  token: '',
  newPassword: '',
  confirmPassword: '',
})
const data = reactive({
      loginForm: {
        username: '',
        password: ''
  },
  rules: {
    username: [
      { required: true, message: 'Please enter your account or email', trigger: 'blur' }
    ],
    password: [
      { required: true, message: 'Please enter your password', trigger: 'blur' }
    ]
  }
})

const handleSubmit = () => {
  myform.value?.validate().then(() => {
    handleLogin()
  }).catch(() => {
    message.warn('Cannot be blank')
  })
}

const handleLogin = async () => {
  loginBtn.value = true
  try {
    await userStore.adminLogin({
      username: data.loginForm.username,
      password: data.loginForm.password,
    })
    const requestedPath = String(route.query.redirect || '')
    const destination = requestedPath.startsWith('/admin/') && requestedPath !== '/adminLogin'
      ? requestedPath
      : '/admin/schedule'
    message.success('Login Successful!')
    window.location.assign(destination)
  } catch (error: any) {
    loginBtn.value = false
    message.warn(error?.msg || 'Login Failed')
  }
}

const openForgotPassword = () => {
  if (!passwordRecoveryEnabled) return
  forgot.visible = true
  forgot.loading = false
  forgot.identifier = ''
  forgot.resetUrl = ''
}

const closeForgotPassword = () => {
  forgot.visible = false
  forgot.loading = false
  forgot.identifier = ''
  forgot.resetUrl = ''
}

const requestResetLink = async () => {
  if (!forgot.identifier.trim()) {
    message.warning('Enter an account or recovery email')
    return
  }
  forgot.loading = true
  try {
    const response = await requestPasswordResetApi({ identifier: forgot.identifier.trim() })
    forgot.resetUrl = response.data?.reset_url || ''
    message.success(response.msg || 'Reset instructions sent')
  } catch (error: any) {
    message.error(error?.msg || 'Unable to request a reset link')
  } finally {
    forgot.loading = false
  }
}

const showResetFromRoute = () => {
  if (!passwordRecoveryEnabled) return
  const token = String(route.query.reset_token || '')
  if (!token) return
  closeForgotPassword()
  reset.token = token
  reset.newPassword = ''
  reset.confirmPassword = ''
  reset.visible = true
}

const cancelResetPassword = async () => {
  reset.visible = false
  reset.loading = false
  reset.token = ''
  reset.newPassword = ''
  reset.confirmPassword = ''
  await router.replace({ path: '/adminLogin' })
}

const saveResetPassword = async () => {
  if (reset.newPassword.length < 8) {
    message.warning('New password must be at least 8 characters')
    return
  }
  if (reset.newPassword !== reset.confirmPassword) {
    message.warning('New passwords do not match')
    return
  }
  reset.loading = true
  try {
    const response = await resetPasswordApi({
      token: reset.token,
      new_password: reset.newPassword,
      confirm_password: reset.confirmPassword,
    })
    data.loginForm.username = response.data?.username || ''
    data.loginForm.password = ''
    message.success(`Password reset for ${data.loginForm.username}. The account name has not changed.`)
    await cancelResetPassword()
  } catch (error: any) {
    reset.loading = false
    message.error(error?.msg || 'Unable to reset password')
  }
}

onMounted(showResetFromRoute)
watch(() => route.query.reset_token, showResetFromRoute)


</script>

<style lang="less" scoped>
#userLayout {
  position: relative;
  height: 100vh;
  width: 100%;
  height: 100%;
  background-image: url('../images/admin-bg.jpg');
  background-position: center;
  background-repeat: no-repeat;
  background-size: cover;

  .user-layout-header {
    height: 80px;
    padding: 0 24px;
    color: fade(#000, 85%);
    font-size: 28px;
    font-weight: bold;
    line-height: 80px;

    .logo {
      width: 36px;
      height: 36px;
      margin-right: 16px;
      margin-top: -4px;
    }
  }

  .main-container {
    // width: 100%;
    // height: calc(100vh - 160px);
    // background-image: url('../images/admin-bg.jpg');
    // background-position: center;
    // background-repeat: no-repeat;
    // background-size: cover;

    .main {
      position: absolute;
      right: 80px;
      top: 50%;
      display: flex;
      transform: translate(0, -50%);
      border-radius: 8px;
      overflow: hidden;
      -webkit-box-shadow: 2px 2px 6px #aaa;
      box-shadow: 2px 2px 6px #aaa;

      .main_right {
        background: #ffffff;
        padding: 24px;
        width: 420px;
        user-select: none;

        .sys_title {
          font-size: 24px;
          color: fade(#000, 85%);
          font-weight: bold;
          user-select: none;
          padding-bottom: 8px;
        }

        :deep(.ant-form-item label) {
          font-weight: bold;
        }

        .flex {
          align-items: center;
          display: flex;
          justify-content: space-between;
        }

        .forget_password {
          cursor: pointer;
        }

        .forgot-row {
          display: flex;
          justify-content: flex-end;
          margin-top: -12px;
        }

        .login-button {
          background: linear-gradient(128deg, #00aaeb, #00c1cd 59%, #0ac2b0 100%);
        }
      }

      .error-tip {
        text-align: center;
      }
    }
  }

  .footer {
    height: 80px;
  }
}

.reset-alert {
  margin-bottom: 18px;
}

.local-reset-link {
  display: inline-block;
  margin-top: 4px;
}

@media (max-width: 640px) {
  #userLayout {
    min-height: 100vh;

    .user-layout-header {
      height: 64px;
      padding: 0 16px;
      font-size: 21px;
      line-height: 64px;

      .logo {
        width: 30px;
        height: 30px;
        margin-right: 10px;
      }
    }

    .main-container .main {
      top: 50%;
      right: 12px;
      left: 12px;
      width: auto;
      transform: translate(0, -50%);

      .main_right {
        width: 100%;
        box-sizing: border-box;
        padding: 20px 16px;

        .sys_title {
          font-size: 21px;
        }
      }
    }

    .footer {
      height: 24px;
    }
  }
}
</style>
