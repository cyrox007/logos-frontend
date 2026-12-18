import { createRouter, createWebHistory } from 'vue-router';

import HomePage from '@/pages/HomePage.vue';
import CatalogPage from '@/pages/CatalogPage.vue';
import CategoryPage from '@/pages/CategoryPage.vue';
import PublicationPage from '@/pages/PublicationPage.vue';

const routes = [
    { path: '/', component: HomePage, name: 'home' },
    { path: '/catalog', component: CatalogPage, name: 'catalog' },
    { path: '/catalog/:catName', component: CategoryPage, name: 'category', props: true },
    {
        path: '/catalog/:catName/:slug',
        component: PublicationPage,
        name: 'publication',
        props: true
    },

    // Старые адреса продолжают работать после изменения структуры каталога.
    { path: '/lecture', redirect: { name: 'catalog' } },
    {
        path: '/lecture/:catName',
        redirect: to => ({ name: 'category', params: { catName: to.params.catName } })
    },
    {
        path: '/lecture/:catName/:slug',
        redirect: to => ({
            name: 'publication',
            params: { catName: to.params.catName, slug: to.params.slug }
        })
    }
];

// Не регистрируем маршрут редактора в обычной сборке. Включение только для
// стенда с тем же HTTPS-origin и отдельно настроенным API редактора.
if (process.env.VUE_APP_LOGOS_EDITOR === '1') {
    const editor = () => import('@/pages/EditorDraftPage.vue');
    routes.push(
        { path: '/editor', name: 'editor-drafts', component: editor },
        { path: '/editor/drafts/:uid', name: 'editor-draft', component: editor, props: true }
    );
}
routes.push({ path: '/:pathMatch(.*)*', redirect: '/' });

const router = createRouter({
    history: createWebHistory(),
    routes,
    scrollBehavior(to, from, savedPosition) {
        if (savedPosition) return savedPosition;
        if (to.hash && to.name === 'publication') return false;
        if (to.name === 'editor-drafts' && to.hash.startsWith('#qr=')) return { top: 0 };
        if (to.hash) {
            const reducedMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
            return { el: to.hash, top: 110, behavior: reducedMotion ? 'auto' : 'smooth' };
        }
        return { top: 0 };
    }
});

export default router;
