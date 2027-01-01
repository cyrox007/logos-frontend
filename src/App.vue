<template>
    <div class="site-shell">
        <SiteHeader v-if="!$route.meta.editor" />
        <Transition name="brand-intro">
            <div
                v-if="showIntro && !$route.meta.editor"
                class="brand-intro"
                role="status"
                aria-live="polite"
            >
                <div class="brand-intro__panel">
                    <span class="sr-only">Загружаем библиотеку Logos…</span>
                    <KnowledgeLoader variant="full" />
                </div>
            </div>
        </Transition>
        <router-view v-slot="{ Component, route }">
            <Transition name="page-fade" mode="out-in">
                <component
                    :is="Component"
                    :key="route.path"
                    @loading-change="loading => onPageLoading(route.fullPath, loading)"
                />
            </Transition>
        </router-view>
        <SiteFooter v-if="!$route.meta.editor" />
        <component :is="metricaConsent" v-if="metricaConsent && !$route.meta.editor" />
    </div>
</template>

<script>
import { defineAsyncComponent, markRaw } from 'vue';
import { loadSiteSettings } from '@/domain/site-settings';
import SiteHeader from '@/components/layout/SiteHeader.vue';
import SiteFooter from '@/components/layout/SiteFooter.vue';
import KnowledgeLoader from '@/components/ui/KnowledgeLoader.vue';
import { createBrandLoadingController } from '@/domain/brand-loading.mjs';

// The hosted editor build never imports the external analytics loader at all.
const metricaConsent =
    process.env.VUE_APP_LOGOS_EDITOR === '1'
        ? null
        : markRaw(defineAsyncComponent(() => import('@/components/layout/MetricaConsent.vue')));

export default {
    name: 'App',
    components: { SiteHeader, SiteFooter, KnowledgeLoader },
    data() {
        return { showIntro: false, loadingController: null, metricaConsent };
    },
    watch: {
        '$route.fullPath'(path) {
            this.loadingController?.navigate(path);
        }
    },
    created() {
        loadSiteSettings();
        this.loadingController = createBrandLoadingController({
            schedule: (callback, delay) => window.setTimeout(callback, delay),
            cancel: timer => window.clearTimeout(timer),
            notify: visible => {
                // Не перекрываем сайт анимацией, когда пользователь отключил движение.
                this.showIntro =
                    visible && !window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
            }
        });
    },
    beforeUnmount() {
        this.loadingController?.dispose();
    },
    methods: {
        onPageLoading(path, loading) {
            if (path !== this.$route.fullPath) return;
            if (loading) this.loadingController.start(path);
            else this.loadingController.finish(path);
        }
    }
};
</script>
