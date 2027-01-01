<template>
    <div class="editor-shell">
        <a class="editor-shell__skip" href="#editor-content">Перейти к содержимому</a>
        <header class="editor-shell__header">
            <div class="editor-shell__brand">
                <RouterLink :to="{ name: 'editor-drafts' }" class="editor-shell__brand-link">
                    <strong>Логос</strong><small>Редакция</small>
                </RouterLink>
                <RouterLink :to="{ name: 'home' }" class="editor-shell__site"
                    >Открыть сайт</RouterLink
                >
            </div>
            <div class="editor-shell__account">
                <small v-if="roleLabel">{{ roleLabel }}</small>
                <slot name="account" />
                <RouterLink
                    v-if="!managed && roleLabel"
                    :to="{ name: 'editor-drafts' }"
                    class="editor-shell__site"
                    >Сеанс редакции</RouterLink
                >
            </div>
        </header>
        <div
            class="editor-shell__workspace"
            :class="{ 'editor-shell__workspace--with-nav': entries.length }"
        >
            <nav v-if="entries.length" class="editor-shell__nav" aria-label="Разделы редакции">
                <p class="editor-shell__label">Управление</p>
                <ul>
                    <li
                        v-for="entry in entries"
                        :key="entry.key"
                        :class="{ 'is-active': entry.active }"
                    >
                        <RouterLink
                            v-if="entry.to"
                            :to="entry.to"
                            :aria-current="entry.active ? 'page' : null"
                            >{{ entry.label }}</RouterLink
                        >
                        <button
                            v-else
                            type="button"
                            :aria-pressed="entry.active"
                            :disabled="busy"
                            @click="$emit('select', entry.key)"
                        >
                            {{ entry.label }}
                        </button>
                    </li>
                </ul>
            </nav>
            <div id="editor-content" class="editor-shell__content" tabindex="-1"><slot /></div>
        </div>
    </div>
</template>

<script setup>
import { computed, onMounted, onBeforeUnmount, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { editorNavigation } from '@/domain/editor-navigation.mjs';
const props = defineProps({
    managed: Boolean,
    capability: { type: Object, default: null },
    section: { type: String, default: 'materials' },
    materialQuery: { type: Object, default: () => ({}) },
    busy: Boolean
});
defineEmits(['select']);
const route = useRoute();
const router = useRouter();
const verified = ref(null);
let request = null;
let generation = 0;
const current = computed(() => (props.managed ? props.capability : verified.value));
const roles = {
    admin: 'Администратор',
    chief: 'Главный редактор',
    editor: 'Редактор',
    author: 'Автор',
    corrector: 'Корректор'
};
const roleLabel = computed(() => roles[current.value?.role] || '');
const entries = computed(() =>
    editorNavigation({
        permissions: current.value?.permissions,
        routeName: route.name,
        section: props.section,
        query: props.materialQuery,
        hasRoute: name => router.hasRoute(name)
    })
);
function invalidate() {
    generation++;
    request?.abort();
    verified.value = null;
}
async function refresh() {
    if (props.managed || !window.isSecureContext || window.location.protocol !== 'https:') return;
    invalidate();
    const own = generation;
    request = new AbortController();
    try {
        const response = await fetch('/api/editor/me', {
            credentials: 'same-origin',
            cache: 'no-store',
            redirect: 'error',
            signal: request.signal
        });
        if (response.status !== 200 || own !== generation) return;
        const data = await response.json();
        if (
            own === generation &&
            Array.isArray(data?.permissions) &&
            Object.prototype.hasOwnProperty.call(roles, data.role)
        )
            verified.value = data;
    } catch {
        /* No privileged navigation on absent/unverified session. */
    }
}
onMounted(refresh);
onBeforeUnmount(invalidate);
defineExpose({ invalidate });
</script>

<style scoped>
.editor-shell {
    --editor-page: #e7e6e1;
    --editor-surface: #f4f2ed;
    --editor-border: #d2d1cb;
    --editor-text: #333b47;
    --editor-sidebar: #222b3a;
    --editor-accent: #267f5d;
    color: var(--editor-text);
    background: var(--editor-page);
    min-height: 100vh;
}
.editor-shell__skip {
    position: absolute;
    transform: translateY(-200%);
    z-index: 20;
}
.editor-shell__skip:focus {
    transform: none;
    padding: 10px;
    background: var(--editor-surface);
}
.editor-shell__header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    min-height: 64px;
    padding: 8px 20px;
    background: var(--editor-surface);
    border-bottom: 1px solid var(--editor-border);
    flex-wrap: wrap;
}
.editor-shell__account {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 12px;
}
.editor-shell__brand {
    display: flex;
    align-items: center;
    gap: 20px;
    min-width: 0;
}
.editor-shell__brand-link {
    display: grid;
    text-decoration: none;
    color: inherit;
}
.editor-shell__brand-link small {
    color: #646b76;
}
.editor-shell__site {
    display: flex;
    align-items: center;
    min-height: 44px;
    color: #1d6149;
}
.editor-shell__workspace {
    display: flex;
    min-height: calc(100vh - 64px);
}
.editor-shell__nav {
    flex: 0 0 236px;
    background: var(--editor-sidebar);
    padding: 18px 10px;
    min-width: 0;
}
.editor-shell__label {
    color: #a7b3c5;
    text-transform: uppercase;
    letter-spacing: 0.09em;
    font-size: 0.75rem;
    margin: 0 12px 9px;
}
.editor-shell__nav ul {
    display: grid;
    gap: 5px;
    list-style: none;
    margin: 0;
    padding: 0;
}
.editor-shell__nav li {
    min-width: 0;
}
.editor-shell__nav :is(a, button) {
    display: flex;
    width: 100%;
    min-height: 44px;
    padding: 10px 12px;
    align-items: center;
    text-decoration: none;
    border: 0;
    border-radius: 10px;
    background: transparent;
    color: #d4dfef;
    text-align: start;
    font: inherit;
    cursor: pointer;
    overflow-wrap: anywhere;
}
.editor-shell__nav :is(a, button):hover {
    background: #303e51;
    color: #fff;
}
.editor-shell__nav .is-active :is(a, button) {
    background: #355747;
    box-shadow: inset 3px 0 #9bcbae;
    color: #fff;
    font-weight: 700;
}
.editor-shell__nav :is(a, button):disabled {
    opacity: 0.6;
    cursor: default;
}
.editor-shell :is(a, button):focus-visible {
    outline: 3px solid #ae8745;
    outline-offset: 3px;
}
.editor-shell__content {
    min-width: 0;
    flex: 1;
    --color-surface: var(--editor-surface);
    --color-border: var(--editor-border);
    --color-text: var(--editor-text);
}
.editor-shell__content :deep(.container) {
    width: calc(100% - 32px);
    max-width: 1440px;
}
.editor-shell__content :deep(h1:not(.article-sheet__content h1)),
.editor-shell__content :deep(h2:not(.article-sheet__content h2)),
.editor-shell__content :deep(h3:not(.article-sheet__content h3)),
.editor-shell__content :deep(h4:not(.article-sheet__content h4)) {
    font-family: var(--font-body);
    font-weight: 650;
    letter-spacing: normal;
    line-height: 1.25;
    text-wrap: wrap;
    overflow-wrap: anywhere;
}
.editor-shell__content :deep(h1:not(.article-sheet__content h1)) {
    font-size: 26px;
    margin: 0;
}
.editor-shell__content :deep(h2:not(.article-sheet__content h2)) {
    font-size: 19px;
    margin: 0 0 4px;
}
.editor-shell__content :deep(h3:not(.article-sheet__content h3)) {
    font-size: 16px;
    margin: 0 0 4px;
}
.editor-shell__content :deep(h4:not(.article-sheet__content h4)) {
    font-size: 14px;
}
.editor-shell__content :deep(p:not(.article-sheet__content p)) {
    line-height: 1.45;
}
.editor-shell__content :deep(.publication-list) {
    padding: 14px 0 28px;
}
.editor-shell__content :deep(.publication-list__header) {
    padding: 8px 0 10px;
    margin-bottom: 10px;
}
.editor-shell__content :deep(.publication-list__header h1) {
    font-size: 26px;
    line-height: 1.2;
    margin: 0;
}
.editor-shell__content :deep(.publication-list__header p) {
    font-size: 14px;
    margin-top: 5px;
    line-height: 1.4;
}
.editor-shell__content :deep(.publication-list__toolbar) {
    gap: 8px;
    padding: 8px 0;
}
.editor-shell__content :deep(.breadcrumbs) {
    gap: 6px;
    margin-bottom: 6px;
    font-size: 12px;
}
.editor-shell__content :deep(.button) {
    min-height: 36px;
    padding: 7px 12px;
    gap: 6px;
    font-size: 13px;
    border-radius: 7px;
    box-shadow: none;
}
.editor-shell__content :deep(.button:hover) {
    transform: none;
}
.editor-shell__content :deep(.settings-form),
.editor-shell__content :deep(.category-form),
.editor-shell__content :deep(.collection-form) {
    gap: 10px;
    margin: 10px 0 18px;
    max-width: none;
}
.editor-shell__content :deep(.settings-form),
.editor-shell__content :deep(.category-form) {
    padding: 12px 14px;
    background: var(--editor-surface);
    border: 1px solid var(--editor-border);
    border-radius: 10px;
}
.editor-shell__content :deep(.settings-form label),
.editor-shell__content :deep(.category-form label) {
    gap: 4px;
    font-size: 14px;
}
.editor-shell__content :deep(input:not([type='checkbox']):not([type='radio'])),
.editor-shell__content :deep(select),
.editor-shell__content :deep(textarea) {
    border-color: var(--editor-border);
    border-radius: 7px;
    background: #eceae4;
    min-height: 36px;
    max-width: 100%;
}
.editor-shell__content :deep(.settings-row),
.editor-shell__content :deep(.page-fields),
.editor-shell__content :deep(.collection-form-fields) {
    gap: 8px;
    margin-block: 6px;
}
.editor-shell__content :deep(.async-state) {
    padding: 16px;
}
@media (max-width: 980px) {
    .editor-shell__content :deep(.button),
    .editor-shell__content :deep(input:not([type='checkbox']):not([type='radio'])),
    .editor-shell__content :deep(select) {
        min-height: 44px;
    }
    .editor-shell__content :deep(h1:not(.article-sheet__content h1)),
    .editor-shell__content :deep(.publication-list__header h1) {
        font-size: 24px;
    }
}
@media (min-width: 981px) {
    .editor-shell__header {
        position: sticky;
        top: 0;
        z-index: 20;
    }
    .editor-shell__workspace--with-nav {
        background: linear-gradient(
            to right,
            var(--editor-sidebar) 236px,
            var(--editor-page) 236px
        );
    }
    .editor-shell__nav {
        position: sticky;
        top: 64px;
        align-self: flex-start;
        min-height: calc(100vh - 64px);
        max-height: calc(100vh - 64px);
        overflow-y: auto;
    }
    .editor-shell__content {
        scroll-margin-top: 64px;
    }
}
@media (max-width: 980px) {
    .editor-shell__workspace {
        flex-direction: column;
    }
    .editor-shell__nav {
        flex: 0 0 auto;
        padding: 8px 10px;
    }
    .editor-shell__label {
        display: none;
    }
    .editor-shell__nav ul {
        display: flex;
        overflow-x: auto;
        padding-bottom: 3px;
    }
    .editor-shell__nav li {
        flex: 0 0 auto;
    }
    .editor-shell__nav :is(a, button) {
        white-space: nowrap;
    }
    .editor-shell__header {
        padding-inline: 12px;
    }
    .editor-shell__account {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 12px;
    }
    .editor-shell__brand {
        gap: 12px;
    }
}
</style>
