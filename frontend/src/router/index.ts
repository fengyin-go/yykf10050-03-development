import { createRouter, createWebHistory } from 'vue-router'

import Overview from '@/views/Overview.vue'
import WorkbenchView from '@/views/WorkbenchView.vue'
import CompareWorkbench from '@/views/CompareWorkbench.vue'
import VersionCompareView from '@/views/VersionCompareView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'overview', component: Overview },
    // 版本比对模块拥有独立的结果列表页与新增的版本对照视图。
    { path: '/compare', name: 'compare', component: CompareWorkbench },
    { path: '/compare/version', name: 'compare-version', component: VersionCompareView },
    { path: '/:moduleKey', name: 'module', component: WorkbenchView, props: true },
  ],
})

export default router
