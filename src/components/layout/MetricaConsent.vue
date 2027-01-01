<template>
    <aside
        v-if="counter && publicRoute"
        class="analytics-consent"
        :class="{ 'analytics-consent--open': choice === null || expanded }"
        aria-label="Настройки аналитики"
    >
        <div v-if="choice === null || expanded" class="analytics-consent__notice">
            <p>
                Разрешить необязательную аналитику Яндекс Метрики? При согласии сервис получит
                сведения о посещении публичных страниц, браузере и устройстве, IP-адресе и cookies
                для статистики посещений. Запись сессий и форм отключена.
                <a
                    href="https://yandex.ru/legal/confidential/ru/"
                    target="_blank"
                    rel="noopener noreferrer"
                    >Политика Яндекса</a
                >. Выбор можно изменить в настройках аналитики.
            </p>
            <div class="analytics-consent__actions">
                <button type="button" class="button button--outline" @click="choose('reject')">
                    Отклонить
                </button>
                <button type="button" class="button button--outline" @click="choose('accept')">
                    Разрешить
                </button>
            </div>
        </div>
        <div v-else class="container analytics-consent__settings">
            <button type="button" class="analytics-consent__link" @click="expanded = true">
                Настройки аналитики
            </button>
        </div>
    </aside>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { siteSettings } from '@/domain/site-settings';
import {
    cleanMetricaRoute,
    createMetricaTracker,
    loadMetricaScript,
    metricaCounter,
    metricaPage,
    publicMetricaRoute,
    readMetricaChoice,
    safeMetricaReferrer,
    writeMetricaChoice,
    METRICA_CHOICE_KEY
} from '@/domain/metrica.mjs';

const route = useRoute();
const router = useRouter();
const counter = computed(() => metricaCounter(siteSettings.value.metrica_counter_id));
const publicRoute = computed(() => publicMetricaRoute(route));
const expanded = ref(false);
const choice = ref(null);
const storage = {
    getItem: key => window.localStorage.getItem(key),
    setItem: (key, value) => window.localStorage.setItem(key, value)
};
const tracker = createMetricaTracker({
    load: () => loadMetricaScript(window, document),
    call: (...args) => window.ym(...args),
    referrer: safeMetricaReferrer(document.referrer, window.location.origin)
});
let observer;
let beforeRoute;
let afterRoute;
let unsafeTransition = false;
function refresh() {
    const canonical = document.head.querySelector('link[rel="canonical"]')?.href;
    const robots = document.head.querySelector('meta[name="robots"]')?.content || '';
    tracker.update({
        counter: counter.value,
        allowed: choice.value === 'accept',
        eligible: !unsafeTransition && cleanMetricaRoute(route),
        page: /\bnoindex\b/i.test(robots)
            ? null
            : metricaPage(route, canonical, window.location.origin)
    });
}
function readChoice() {
    choice.value = readMetricaChoice(storage, counter.value);
    expanded.value = false;
    refresh();
}
function choose(next) {
    if (!counter.value) return;
    choice.value = next;
    writeMetricaChoice(storage, counter.value, next);
    expanded.value = false;
    refresh();
}
function synchronize(event) {
    if (event.key === METRICA_CHOICE_KEY || event.key === null) readChoice();
}
watch(counter, readChoice, { immediate: true });
watch(() => route.fullPath, refresh, { flush: 'post' });

onMounted(() => {
    // Includes confirmed canonical updates after dynamic public-page requests.
    observer = new MutationObserver(refresh);
    observer.observe(document.head, {
        subtree: true,
        childList: true,
        attributes: true,
        attributeFilter: ['href', 'content']
    });
    beforeRoute = router.beforeEach(to => {
        unsafeTransition = !cleanMetricaRoute(to);
        if (unsafeTransition) {
            tracker.update({
                counter: counter.value,
                allowed: choice.value === 'accept',
                eligible: false,
                page: null
            });
        }
    });
    afterRoute = router.afterEach(() => {
        unsafeTransition = false;
        refresh();
    });
    window.addEventListener('storage', synchronize);
    refresh();
});
onBeforeUnmount(() => {
    observer?.disconnect();
    beforeRoute?.();
    afterRoute?.();
    window.removeEventListener('storage', synchronize);
    tracker.dispose();
});
</script>

<style scoped>
.analytics-consent--open {
    position: fixed;
    z-index: 20;
    bottom: max(12px, env(safe-area-inset-bottom));
    left: 12px;
    right: 12px;
    max-width: 720px;
    margin: 0 auto;
}
.analytics-consent__notice {
    padding: 14px 16px;
    border: 1px solid var(--color-border);
    border-radius: 12px;
    background: #fff;
    box-shadow: 0 5px 24px #17251922;
    color: var(--color-text);
    font-size: 13px;
    line-height: 1.5;
}
.analytics-consent__notice p {
    margin: 0 0 10px;
}
.analytics-consent__actions {
    display: flex;
    gap: 8px;
    justify-content: flex-end;
}
.analytics-consent__actions button {
    min-height: 44px;
    flex: 0 1 144px;
}
.analytics-consent__settings {
    display: flex;
    justify-content: flex-end;
}
.analytics-consent__link {
    min-height: 44px;
    padding: 8px;
    border: 0;
    background: transparent;
    color: var(--color-text-muted);
    font: inherit;
    text-decoration: underline;
    cursor: pointer;
}
</style>
