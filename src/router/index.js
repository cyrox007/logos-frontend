import { sameWorkspaceResearch } from '@/domain/editor-workspace.mjs';
import { createRouter, createWebHistory } from 'vue-router';
import { resolveEditorEntryPath } from '@/domain/editor-entry-path.mjs';

import HomePage from '@/pages/HomePage.vue';
import CatalogPage from '@/pages/CatalogPage.vue';
import CategoryPage from '@/pages/CategoryPage.vue';
import PublicationPage from '@/pages/PublicationPage.vue';
import AuthorPage from '@/pages/AuthorPage.vue';
import NotFoundPage from '@/pages/NotFoundPage.vue';

// Cookie access is scoped to the URL of the loaded document, not reliably
// updated by history.pushState across path boundaries.
const initialCatalogDocument = /^\/catalog(?:\/|$)/.test(window.location.pathname);

const routes = [
    {
        path: '/dictionary',
        name: 'dictionary',
        component: () => import('@/pages/DictionaryPage.vue')
    },
    {
        path: '/info/:slug',
        name: 'info-page',
        component: () => import('@/pages/InfoPage.vue'),
        props: true
    },
    { path: '/', component: HomePage, name: 'home' },
    {
        path: '/projects/:slug',
        name: 'project',
        component: () => import('@/pages/ProjectPage.vue'),
        props: true
    },
    {
        path: '/works/:identifier',
        name: 'work',
        component: () => import('@/pages/ReferencePage.vue'),
        props: route => ({ kind: 'works', identifier: route.params.identifier })
    },
    {
        path: '/sources/:identifier',
        name: 'source',
        component: () => import('@/pages/ReferencePage.vue'),
        props: route => ({ kind: 'sources', identifier: route.params.identifier })
    },
    {
        path: '/sources',
        name: 'sources',
        component: () => import('@/pages/ReferencePage.vue'),
        props: { kind: 'sources' }
    },
    { path: '/catalog', component: CatalogPage, name: 'catalog' },
    { path: '/authors/:authorId', component: AuthorPage, name: 'author' },
    { path: '/materials', component: CategoryPage, name: 'all-materials' },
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
    const meta = document.querySelector('meta[name="logos-editor-entry-path"]');
    const editorPath = resolveEditorEntryPath(meta ? meta.content : undefined);
    if (editorPath) {
        const editor = () => import('@/pages/EditorDraftPage.vue');
        routes.push(
            {
                path: `${editorPath}/settings`,
                name: 'editor-settings',
                component: () => import('@/pages/EditorSiteSettingsPage.vue'),
                sensitive: true,
                meta: { editor: true }
            },
            {
                path: editorPath,
                name: 'editor-drafts',
                component: editor,
                sensitive: true,
                meta: { editor: true }
            },
            {
                path: `${editorPath}/collections`,
                name: 'editor-collections',
                component: () => import('@/pages/EditorCollectionsPage.vue'),
                sensitive: true,
                meta: { editor: true }
            },
            {
                path: `${editorPath}/categories`,
                name: 'editor-categories',
                component: () => import('@/pages/EditorCategoriesPage.vue'),
                sensitive: true,
                meta: { editor: true }
            },
            {
                path: `${editorPath}/drafts/:uid`,
                name: 'editor-draft',
                component: editor,
                props: true,
                sensitive: true,
                meta: { editor: true }
            }
        );
    }
}
routes.push({ path: '/:pathMatch(.*)*', name: 'not-found', component: NotFoundPage });

const router = createRouter({
    history: createWebHistory(),
    routes,
    scrollBehavior(to, from, savedPosition) {
        if (sameWorkspaceResearch(to, from)) return false;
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

// Preserve the privacy-scoped reader cookie when entering from a document
// outside /catalog. A single normal document navigation establishes scope;
// subsequent article/TOC navigation inside this document remains SPA-based.
router.beforeEach((to, from) => {
    if (!initialCatalogDocument && to.name === 'publication' && to.path.startsWith('/catalog/')) {
        if (from.name) window.location.assign(to.fullPath);
        else window.location.replace(to.fullPath);
        return false;
    }
});

export default router;
