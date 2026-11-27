<template>
  <div>
    <!--页面区域-->
    <div class="page-view">
      <div class="table-operations">
        <a-space>
          <a-button type="primary" @click="handleAdd">New</a-button>
          <a-button danger @click="handleBatchDelete">Mass Delete</a-button>
          <a-button @click="openBulkPasswordReset">Reset selected parents</a-button>
          <a-input-search addon-before="User" placeholder="ID, username, nickname, phone or email" enter-button @search="onSearch" @change="onSearchChange" />
        </a-space>
      </div>
      <a-table
        size="middle"
        rowKey="id"
        :loading="data.loading"
        :columns="columns"
        :data-source="data.userList"
        :scroll="{ x: 'max-content' }"
        :row-selection="rowSelection"
        :pagination="{
          size: 'default',
          current: data.page,
          pageSize: data.pageSize,
          onChange: (current) => (data.page = current),
          showSizeChanger: false,
          showTotal: (total) => `Total of ${total} data`,
        }"
      >
        <template #bodyCell="{ text, record, index, column }">
          <template v-if="column.key === 'role'">
            <span>
              <span v-if="text === '0'">Admin</span>
              <span v-if="text === '1'">Parent</span>
              <span v-if="text === '2'">Teacher</span>

            </span>
          </template>
          <template v-if="column.key === 'allow_class_pass'">
            <a-tag :color="record.allow_class_pass ? 'green' : 'default'">
              {{ record.allow_class_pass ? 'Enabled' : 'Off' }}
            </a-tag>
          </template>
          <template v-if="column.key === 'operation'">
            <span>
              <a @click="handleEdit(record)">Edit</a>
              <template v-if="record.role === '1'">
                <a-divider type="vertical" />
                <a @click="openPasswordReset(record)">Reset password</a>
              </template>
              <a-divider type="vertical" />
              <a-popconfirm title="Sure to delete?" ok-text="Yes" cancel-text="No" @confirm="confirmDelete(record)">
                <a href="#" style="color: red;">Delete</a>
              </a-popconfirm>
            </span>
          </template>
        </template>
      </a-table>
    </div>

    <!--弹窗区域-->
    <div>
      <a-modal
        :visible="modal.visile"
        :forceRender="true"
        :title="modal.title"
        ok-text="OK"
        cancel-text="Cancel"
        @cancel="handleCancel"
        @ok="handleOk"
      >
        <div>
          <a-form ref="myform" :label-col="{ style: { width: '80px' } }" :model="modal.form" :rules="modal.rules">
            <a-row :gutter="24">
              <a-col span="24">
                <a-form-item label="Username" name="username">
                  <a-input :disabled="modal.editFlag" placeholder="Please enter" v-model:value="modal.form.username" allowClear />
                </a-form-item>
              </a-col>
              <a-col span="24" v-if="!modal.editFlag">
                <a-form-item label="Password" name="password">
                  <a-input placeholder="Please enter" type="password" v-model:value="modal.form.password" allowClear />
                </a-form-item>
              </a-col>
              <a-col span="24">
                <a-form-item label="Nickname" name="nickname">
                  <a-input placeholder="Please enter" v-model:value="modal.form.nickname" allowClear />
                </a-form-item>
              </a-col>
              <a-col span="24">
                <a-form-item label="Role" name="role">
                  <a-select placeholder="Please select" allowClear v-model:value="modal.form.role">
                    <template v-for="item in modal.roleData">
                      <a-select-option :value="item.id">{{ item.title }}</a-select-option>
                    </template>
                  </a-select>
                </a-form-item>
              </a-col>
              <a-col span="24">
                <a-form-item label="Status" name="status">
                  <a-select placeholder="Please select" allowClear v-model:value="modal.form.status">
                    <a-select-option key="0" value="0">Active</a-select-option>
                    <a-select-option key="1" value="1">Inactive</a-select-option>
                  </a-select>
                </a-form-item>
              </a-col>
              <a-col span="24">
                <a-form-item label="Class Pass">
                  <a-switch
                    v-model:checked="modal.form.allow_class_pass"
                    checked-children="On"
                    un-checked-children="Off"
                  />
                  <span class="field-help">Show class pass booking entry for this parent.</span>
                </a-form-item>
              </a-col>
              <a-col span="24">
                <a-form-item label="E-mail" name="email">
                  <a-input placeholder="Please enter" v-model:value="modal.form.email" allowClear />
                </a-form-item>
              </a-col>
              <a-col span="24">
                <a-form-item label="Phone number" name="mobile">
                  <a-input placeholder="Please enter" v-model:value="modal.form.mobile" allowClear />
                </a-form-item>
              </a-col>
            </a-row>
          </a-form>
        </div>
      </a-modal>

      <a-modal
        :visible="passwordReset.visible"
        :title="passwordReset.bulk ? 'Reset selected parent passwords' : 'Reset parent password'"
        ok-text="Reset password"
        cancel-text="Cancel"
        :confirm-loading="passwordReset.loading"
        @cancel="closePasswordReset"
        @ok="submitPasswordReset"
      >
        <a-descriptions v-if="!passwordReset.bulk" :column="1" bordered size="small" class="password-summary">
          <a-descriptions-item label="Username">{{ passwordReset.username }}</a-descriptions-item>
          <a-descriptions-item label="Bound children">
            {{ passwordReset.children.length ? passwordReset.children.join(', ') : 'No children linked' }}
          </a-descriptions-item>
        </a-descriptions>
        <a-alert
          v-else
          type="warning"
          show-icon
          :message="`${passwordReset.selectedUsers.length} parent accounts will receive the same temporary password.`"
          :description="passwordReset.selectedUsers.join(', ')"
          class="password-alert"
        />
        <a-alert
          type="info"
          show-icon
          message="Only the password and existing login session will change. Children, courses and orders stay linked."
          class="password-alert"
        />
        <a-form layout="vertical">
          <a-form-item label="New password" required>
            <a-input-password v-model:value="passwordReset.newPassword" placeholder="At least 4 characters" />
          </a-form-item>
          <a-form-item label="Confirm password" required>
            <a-input-password v-model:value="passwordReset.confirmPassword" placeholder="Enter the new password again" />
          </a-form-item>
        </a-form>
      </a-modal>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { FormInstance, message } from 'ant-design-vue';
  import { createApi, listApi, updateApi, deleteApi, resetParentPasswordApi, resetParentPasswordsApi } from '/@/api/admin/user';
  import {getFormatTime} from "/@/utils";


  const columns = reactive([
    {
      title: 'User ID',
      dataIndex: 'id',
      key: 'id',
      align: 'center',
    },
    {
      title: 'No.',
      dataIndex: 'index',
      key: 'index',
      align: 'center',
    },
    {
      title: 'Username',
      dataIndex: 'username',
      key: 'username',
      align: 'center',
    },
    {
      title: 'Nickname',
      dataIndex: 'nickname',
      key: 'nickname',
      align: 'center',
    },
    {
      title: 'Role',
      dataIndex: 'role',
      key: 'role',
      align: 'center',
    },
    {
      title: 'Status',
      dataIndex: 'status',
      key: 'status',
      align: 'center',
      customRender: ({ text, record, index, column }) => (text === '0' ? 'Active' : 'Inactive'),
    },
    {
      title: 'E-mail',
      dataIndex: 'email',
      key: 'email',
      align: 'center',
    },
    {
      title: 'Phone Number',
      dataIndex: 'mobile',
      key: 'mobile',
      align: 'center',
    },
    {
      title: 'Class Pass',
      dataIndex: 'allow_class_pass',
      key: 'allow_class_pass',
      align: 'center',
      width: 120,
    },
    {
      title: 'Join Time',
      dataIndex: 'create_time',
      key: 'create_time',
      align: 'center',
    },
    {
      title: 'Operation',
      dataIndex: 'action',
      key: 'operation',
      align: 'center',
      fixed: 'right',
      width: 260,
    },
  ]);

  const beforeUpload = (file: File) => {
    // 改文件名
    const fileName = new Date().getTime().toString() + '.' + file.type.substring(6);
    const copyFile = new File([file], fileName);
    console.log(copyFile);
    modal.form.cover = copyFile;
    return false;
  };

  const fileList = ref([]);

  // 页面数据
  const data = reactive({
    userList: [],
    loading: false,
    currentAdminUserName: '',
    keyword: '',
    selectedRowKeys: [] as any[],
    selectedRows: [] as any[],
    pageSize: 10,
    page: 1,
  });

  // 弹窗数据源
  const modal = reactive({
    visile: false,
    editFlag: false,
    title: '',
    roleData: [
      {
        id: '0',
        title: 'Admin',
      },
      {
        id: '1',
        title: 'Parent',
      },
      {
        id: '2',
        title: 'Teacher',
      },
    ],
    form: {
      id: undefined,
      username: undefined,
      password: undefined,
      role: undefined,
      status: undefined,
      nickname: undefined,
      email: undefined,
      mobile: undefined,
      allow_class_pass: false,
    },
    rules: {
      username: [{ required: true, message: 'Required', trigger: 'change' }],
      password: [{ required: true, message: 'Required', trigger: 'change' }],
      role: [{ required: true, message: 'Required', trigger: 'change' }],
      status: [{ required: true, message: 'Required', trigger: 'change' }],
    },
  });

  const myform = ref<FormInstance>();

  const passwordReset = reactive({
    visible: false,
    loading: false,
    userId: undefined as number | undefined,
    username: '',
    children: [] as string[],
    newPassword: '',
    confirmPassword: '',
    bulk: false,
    selectedIds: [] as number[],
    selectedUsers: [] as string[],
  });

  onMounted(() => {
    getUserList();
  });

  const getUserList = () => {
    data.loading = true;
    listApi({
      keyword: data.keyword,
    })
      .then((res) => {
        data.loading = false;
        console.log(res);
        res.data.forEach((item: any, index: any) => {
          item.index = index + 1;
        });
        data.userList = res.data;
      })
      .catch((err) => {
        data.loading = false;
        console.log(err);
      });
  };

  const onSearchChange = (e: Event) => {
    data.keyword = e?.target?.value;
    console.log(data.keyword);
  };

  const onSearch = () => {
    getUserList();
  };

  const rowSelection = ref({
    onChange: (selectedRowKeys: (string | number)[], selectedRows: DataItem[]) => {
      console.log(`selectedRowKeys: ${selectedRowKeys}`, 'selectedRows: ', selectedRows);
      data.selectedRowKeys = selectedRowKeys;
      data.selectedRows = selectedRows;
    },
  });

  const handleAdd = () => {
    resetModal();
    modal.visile = true;
    modal.editFlag = false;
    modal.title = 'Add New';
    // 重置
    for (const key in modal.form) {
      modal.form[key] = undefined;
    }
    modal.form.allow_class_pass = false;
  };
  const handleEdit = (record: any) => {
    resetModal();
    modal.visile = true;
    modal.editFlag = true;
    modal.title = 'Edit';
    // 重置
    for (const key in modal.form) {
      modal.form[key] = undefined;
    }
    modal.form.allow_class_pass = false;
    for (const key in record) {
      modal.form[key] = record[key];
    }
    modal.form.allow_class_pass = !!record.allow_class_pass;
  };

  const confirmDelete = (record: any) => {
    console.log('delete', record);
    deleteApi({ ids: record.id })
      .then((res) => {
        getUserList();
      })
      .catch((err) => {
        message.warn(err.msg || "操作失败")
      });
  };

  const openPasswordReset = (record: any) => {
    passwordReset.visible = true;
    passwordReset.userId = record.id;
    passwordReset.username = record.username || '';
    passwordReset.children = Array.isArray(record.linked_children) ? record.linked_children : [];
    passwordReset.newPassword = '';
    passwordReset.confirmPassword = '';
    passwordReset.bulk = false;
    passwordReset.selectedIds = [];
    passwordReset.selectedUsers = [];
  };

  const openBulkPasswordReset = () => {
    if (!data.selectedRows.length) {
      message.warn('Select at least one parent account');
      return;
    }
    const nonParents = data.selectedRows.filter((record: any) => record.role !== '1');
    if (nonParents.length) {
      message.warn('Please select Parent accounts only');
      return;
    }
    passwordReset.visible = true;
    passwordReset.bulk = true;
    passwordReset.selectedIds = data.selectedRows.map((record: any) => record.id);
    passwordReset.selectedUsers = data.selectedRows.map((record: any) => record.username);
    passwordReset.newPassword = '';
    passwordReset.confirmPassword = '';
  };

  const closePasswordReset = () => {
    if (!passwordReset.loading) {
      passwordReset.visible = false;
    }
  };

  const submitPasswordReset = () => {
    if (passwordReset.newPassword.length < 4) {
      message.warn('Password must be at least 4 characters');
      return;
    }
    if (passwordReset.newPassword !== passwordReset.confirmPassword) {
      message.warn('Passwords do not match');
      return;
    }
    passwordReset.loading = true;
    const request = passwordReset.bulk ? resetParentPasswordsApi : resetParentPasswordApi;
    request({
      user_id: passwordReset.userId,
      user_ids: passwordReset.selectedIds,
      new_password: passwordReset.newPassword,
      confirm_password: passwordReset.confirmPassword,
    })
      .then(() => {
        message.success(passwordReset.bulk
          ? `Password reset for ${passwordReset.selectedIds.length} parents`
          : `Password reset for ${passwordReset.username}`);
        passwordReset.visible = false;
        if (passwordReset.bulk) {
          data.selectedRowKeys = [];
          data.selectedRows = [];
        }
      })
      .catch((err) => message.warn(err.msg || 'Password reset failed'))
      .finally(() => {
        passwordReset.loading = false;
      });
  };

  const handleBatchDelete = () => {
    console.log(data.selectedRowKeys);
    if (data.selectedRowKeys.length <= 0) {
      console.log('hello');
      message.warn('请勾选删除项');
      return;
    }
    deleteApi({ ids: data.selectedRowKeys.join(',') })
      .then((res) => {
        message.success('删除成功');
        data.selectedRowKeys = [];
        getUserList();
      })
      .catch((err) => {
        message.warn(err.msg || "操作失败")
      });
  };

  const handleOk = () => {
    myform.value
      ?.validate()
      .then(() => {
        const formData = new FormData();
        if (modal.form.username) {
          formData.append('username', modal.form.username);
        }
        if (modal.form.password) {
          formData.append('password', modal.form.password);
        }
        if (modal.form.nickname) {
          formData.append('nickname', modal.form.nickname);
        }
        if (modal.form.role) {
          formData.append('role', modal.form.role);
        }
        if (modal.form.status) {
          formData.append('status', modal.form.status);
        }
        if (modal.form.cover) {
          formData.append('cover', modal.form.cover);
        }
        if (modal.form.mobile) {
          formData.append('mobile', modal.form.mobile);
        }
        if (modal.form.email) {
          formData.append('email', modal.form.email);
        }
        formData.append('allow_class_pass', modal.form.allow_class_pass ? 'true' : 'false');
        if (modal.editFlag) {
          updateApi({
            id: modal.form.id
          },formData)
            .then((res) => {
              hideModal();
              getUserList();
            })
            .catch((err) => {
              console.log(err);
              message.warn(err.msg || "操作失败")
            });
        } else {
          createApi(formData)
            .then((res) => {
              hideModal();
              getUserList();
            })
            .catch((err) => {
              console.log(err);
              message.warn(err.msg || "操作失败")
            });
        }
      })
      .catch((err) => {
        console.log('不能为空');
      });
  };

  const handleCancel = () => {
    hideModal();
  };

  // 恢复表单初始状态
  const resetModal = () => {
    myform.value?.resetFields();
  };

  // 关闭弹窗
  const hideModal = () => {
    modal.visile = false;
  };
</script>

<style scoped lang="less">
  .page-view {
    min-height: 100%;
    background: #fff;
    padding: 24px;
    display: flex;
    flex-direction: column;
  }

  .table-operations {
    margin-bottom: 16px;
    text-align: right;
  }

  .table-operations > button {
    margin-right: 8px;
  }

  .field-help {
    margin-left: 10px;
    color: #6b7280;
    font-size: 12px;
  }

  .password-summary,
  .password-alert {
    margin-bottom: 16px;
  }
</style>
