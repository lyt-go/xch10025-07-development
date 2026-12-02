import { createRouter, createWebHistory } from 'vue-router'

import Overview from '@/views/Overview.vue'
import CrossLinks from '@/views/CrossLinks.vue'
import WorkbenchView from '@/views/WorkbenchView.vue'
import RescueDetailView from '@/views/RescueDetailView.vue'
import ReleaseDetailView from '@/views/ReleaseDetailView.vue'
import TransportView from '@/views/TransportView.vue'
import LabRecheckView from '@/views/LabRecheckView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'overview', component: Overview },
    { path: '/cross-links', name: 'crossLinks', component: CrossLinks },
    { path: '/rescue_record/:id', name: 'rescueDetail', component: RescueDetailView, props: true },
    { path: '/release/:id', name: 'releaseDetail', component: ReleaseDetailView, props: true },
    { path: '/transport', name: 'transport', component: TransportView },
    { path: '/lab-recheck', name: 'labRecheck', component: LabRecheckView },
    { path: '/:moduleKey', name: 'module', component: WorkbenchView, props: true },
  ],
})

export default router