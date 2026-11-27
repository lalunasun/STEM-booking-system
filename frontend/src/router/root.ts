// 路由表
const constantRouterMap = [
  // ************* 前台路由 **************
  {
    path: '/',
    redirect: '/admin'
  },
  {
    path: '/mobile',
    redirect: '/index/mobile'
  },
  {
    path: '/checkin',
    name: 'checkin',
    component: () => import('/@/views/checkin.vue')
  },
  {
    path: '/index',
    name: 'index',
    redirect: '/index/mobile',
    component: () => import('/@/views/index/index.vue'),
    children: [
      {
        path: 'login',
        name: 'login',
        component: () => import('/@/views/index/login.vue')
      },
      {
        path: 'register',
        name: 'register',
        component: () => import('/@/views/index/register.vue')
      },
      {
        path: 'portal',
        name: 'portal',
        component: () => import('/@/views/index/portal.vue')
      },
      {
        path: 'mobile',
        name: 'mobile',
        component: () => import('/@/views/index/mobile.vue')
      },
      {
        path: 'detail',
        name: 'detail',
        component: () => import('/@/views/index/detail.vue')
      },
      {
        path: 'confirm',
        name: 'confirm',
        component: () => import('/@/views/index/confirm.vue')
      },
      {
        path: 'trial',
        name: 'trial',
        component: () => import('/@/views/index/trial.vue')
      },
      {
        path: 'pay',
        name: 'pay',
        component: () => import('/@/views/index/pay.vue')
      },
      {
        path: 'search',
        name: 'search',
        component: () => import('/@/views/index/search.vue')
      },
      {
        path: 'usercenter',
        name: 'usercenter',
        redirect: '/index/usercenter/addressView',
        component: () => import('/@/views/index/usercenter.vue'),
        children: [
          // {
          //   path: 'addressView',
          //   name: 'addressView',
          //   component: () => import('/@/views/index/user/address-view.vue')
          // },
       //   {
       //     path: 'wishThingView',
        //    name: 'wishThingView',
       //     component: () => import('/@/views/index/user/wish-thing-view.vue')
       //   },
      //    {
     //       path: 'collectThingView',
      //      name: 'collectThingView',
       //     component: () => import('/@/views/index/user/collect-thing-view.vue')
       //   },
          {
            path: 'orderView',
            name: 'orderView',
            component: () => import('/@/views/index/user/order-view.vue')
          },
          {
            path: 'childView',
            name: 'childView',
            component: () => import('/@/views/index/user/child-view.vue')
          },
          {
            path: 'userInfoEditView',
            name: 'userInfoEditView',
            component: () => import('/@/views/index/user/userinfo-edit-view.vue')
          },
          // {
          //   path: 'followView',
          //   name: 'followView',
          //   component: () => import('/@/views/index/user/follow-view.vue')
          // },
          // {
          //   path: 'fansView',
          //   name: 'fansView',
          //   component: () => import('/@/views/index/user/fans-view.vue')
          // },
          // {
          //   path: 'scoreView',
          //   name: 'scoreView',
          //   component: () => import('/@/views/index/user/score-view.vue')
          // },
         // {
          //  path: 'commentView',
           // name: 'commentView',
           // component: () => import('/@/views/index/user/comment-view.vue')
          //},
          {
            path: 'securityView',
            name: 'securityView',
            component: () => import('/@/views/index/user/security-view.vue')
          },
          // {
          //   path: 'pushView',
          //   name: 'pushView',
          //   component: () => import('/@/views/index/user/push-view.vue')
          // },
          // {
          //   path: 'messageView',
          //   name: 'messageView',
          //   component: () => import('/@/views/index/user/message-view.vue')
          // },
        ]
      }
    ]
  },
  {
    path: '/adminLogin',
    name: 'adminLogin',
    component: () => import('/@/views/admin/admin-login.vue'),
  },
  {
    path: '/admin',
    name: 'admin',
    redirect: '/admin/schedule',
    component: () => import('/@/views/admin/main.vue'),
    children: [

      { path: 'schedule', name: 'schedule', component: () => import('/@/views/admin/schedule.vue') },
      { path: 'weeklyOverview', name: 'weeklyOverview', component: () => import('/@/views/admin/weekly-overview.vue') },
      { path: 'classroom', name: 'classroom', component: () => import('/@/views/admin/classroom.vue') },
      { path: 'campCheckin', name: 'campCheckin', component: () => import('/@/views/admin/camp-checkin.vue') },
      { path: 'lesson', name: 'lesson', component: () => import('/@/views/admin/lesson.vue') },
      { path: 'term', name: 'term', component: () => import('/@/views/admin/term.vue') },
      { path: 'time', name: 'time', component: () => import('/@/views/admin/time.vue') },
      { path: 'order', name: 'order', component: () => import('/@/views/admin/order.vue') },
      { path: 'classPass', name: 'classPass', component: () => import('/@/views/admin/class-pass.vue') },
      { path: 'courseAdjustment', name: 'courseAdjustment', component: () => import('/@/views/admin/course-adjustment.vue') },
      { path: 'thing', name: 'thing', component: () => import('/@/views/admin/thing.vue') },
      { path: 'course', name: 'course', component: () => import('/@/views/admin/course.vue') },

      { path: 'user', name: 'user', component: () => import('/@/views/admin/user.vue') },
      { path: 'student', name: 'student', component: () => import('/@/views/admin/student.vue') },
      { path: 'comments', name: 'comment', component: () => import('/@/views/admin/comments.vue') },
      { path: 'classification', name: 'classification', component: () => import('/@/views/admin/classification.vue') },
      { path: 'tag', name: 'tag', component: () => import('/@/views/admin/tag.vue') },

      { path: 'notice', name: 'notice', component: () => import('/@/views/admin/notice.vue') },

    ]
  },
];

export default constantRouterMap;
