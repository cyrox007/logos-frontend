<template>
    <section ref="actions" class="article-export-actions" aria-label="Печать, PDF и цитирование">
        <div class="article-export-actions__buttons">
            <button
                type="button"
                class="button button--outline"
                :disabled="downloading"
                @click="downloadPdf"
            >
                {{ downloading ? 'Подготовка PDF…' : 'Скачать PDF' }}
            </button>
            <button type="button" class="button button--outline" @click="printArticle">
                Печать
            </button>
            <button type="button" class="button button--outline" @click="copyText(citation)">
                Копировать цитирование
            </button>
            <button
                type="button"
                class="button button--outline"
                :disabled="!fragment"
                @pointerdown.prevent
                @click="copyFragment"
            >
                Цитировать выделенный фрагмент
            </button>
        </div>
        <p v-if="fragment" class="article-export-actions__fragment">
            Выбранный фрагмент: «{{
                fragment.length > 120 ? fragment.slice(0, 120) + '…' : fragment
            }}»
            <button
                type="button"
                class="button button--outline article-export-actions__reset"
                @click="fragment = ''"
            >
                Сбросить
            </button>
        </p>
        <p v-else class="muted">
            Выделите фрагмент в тексте статьи, чтобы скопировать его с выходными данными.
        </p>
        <p v-if="notice" role="status" aria-live="polite">{{ notice }}</p>
        <p v-if="error" role="alert">{{ error }}</p>
        <div v-if="manual" class="article-export-actions__manual">
            <label for="citation-manual">Скопируйте выделенный текст вручную</label>
            <textarea id="citation-manual" ref="manualField" :value="manual" readonly rows="5" />
        </div>
    </section>
</template>
<script setup>
import { nextTick, onMounted, onBeforeUnmount, ref, watch } from 'vue';
import Config from '@/Config';
const props = defineProps({
    article: { type: Object, required: true },
    citation: { type: String, required: true }
});
const actions = ref(null),
    fragment = ref(''),
    downloading = ref(false),
    notice = ref(''),
    error = ref(''),
    manual = ref(''),
    manualField = ref(null);
const MAX_FRAGMENT = 2000;
const MAX_PDF = 16 * 1024 * 1024;
let activeDownload = null;
let generation = 0;
const objectUrls = new Set();
function selectionChanged() {
    const selection = window.getSelection();
    if (!selection || !selection.rangeCount || selection.isCollapsed) return;
    const root = actions.value?.closest('article')?.querySelector('.article-sheet__content');
    const range = selection.getRangeAt(0);
    if (!root || !root.contains(range.startContainer) || !root.contains(range.endContainer)) {
        fragment.value = '';
        return;
    }
    const text = selection.toString().trim();
    if (text.length > MAX_FRAGMENT) {
        fragment.value = '';
        error.value = 'Выделите фрагмент не длиннее 2000 символов.';
        return;
    }
    fragment.value = text;
    error.value = '';
}
function printArticle() {
    window.print();
}
async function copyText(value) {
    notice.value = error.value = manual.value = '';
    if (!value) return;
    try {
        if (!navigator.clipboard?.writeText) throw new Error('Clipboard unavailable');
        await navigator.clipboard.writeText(value);
        notice.value = 'Цитирование скопировано.';
    } catch {
        manual.value = value;
        await nextTick();
        manualField.value?.focus();
        manualField.value?.select();
    }
}
function copyFragment() {
    if (fragment.value) return copyText('«' + fragment.value + '»\n\n' + props.citation);
}
async function downloadPdf() {
    if (downloading.value) return;
    const current = ++generation;
    const controller = new AbortController();
    activeDownload = controller;
    const timeout = setTimeout(() => controller.abort(), 20000);
    downloading.value = true;
    notice.value = error.value = '';
    try {
        const version = props.article.published_version;
        const url =
            Config.server +
            '/api/public/v1/sites/logos/publications/' +
            encodeURIComponent(props.article.slug) +
            '/pdf' +
            (Number.isSafeInteger(version) && version >= 0 ? '?expected_version=' + version : '');
        const response = await fetch(url, {
            credentials: 'omit',
            cache: 'no-store',
            signal: controller.signal,
            headers: { Accept: 'application/pdf' }
        });
        if (response.status === 409)
            throw new Error('Материал был обновлён. Откройте актуальную статью и повторите.');
        if (response.status === 404) throw new Error('Материал снят с публикации или не найден.');
        if (response.status === 422)
            throw new Error('Статья превышает предел PDF. Можно воспользоваться печатью.');
        if (response.status === 429)
            throw new Error('Подготовка PDF занята. Повторите немного позже.');
        const length = Number(response.headers.get('Content-Length') || 0);
        if (
            !response.ok ||
            response.headers.get('Content-Type')?.split(';')[0] !== 'application/pdf' ||
            length > MAX_PDF
        )
            throw new Error('Не удалось подготовить PDF. Можно воспользоваться печатью.');
        const blob = await response.blob();
        if (current !== generation) return;
        if (!blob.size || blob.size > MAX_PDF)
            throw new Error('Документ превышает допустимый размер.');
        const objectUrl = URL.createObjectURL(blob);
        objectUrls.add(objectUrl);
        const link = document.createElement('a');
        link.href = objectUrl;
        const safe =
            String(props.article.slug)
                .replace(/[^a-zA-Z0-9-]+/g, '-')
                .slice(0, 100) || 'publication';
        link.download = safe + (Number.isSafeInteger(version) ? '-v' + version : '') + '.pdf';
        document.body.appendChild(link);
        link.click();
        link.remove();
        setTimeout(() => {
            URL.revokeObjectURL(objectUrl);
            objectUrls.delete(objectUrl);
        }, 1000);
        notice.value = 'PDF подготовлен.';
    } catch (failure) {
        if (current !== generation) return;
        error.value =
            failure?.name === 'AbortError'
                ? 'Время подготовки PDF истекло. Повторите позже.'
                : failure?.message || 'Не удалось подготовить PDF.';
    } finally {
        clearTimeout(timeout);
        if (current === generation) {
            downloading.value = false;
            activeDownload = null;
        }
    }
}
watch(
    () => [props.article.slug, props.article.published_version, props.article.edition_published_at],
    () => {
        generation++;
        activeDownload?.abort();
        downloading.value = false;
        fragment.value = manual.value = notice.value = error.value = '';
    }
);
onMounted(() => document.addEventListener('selectionchange', selectionChanged));
onBeforeUnmount(() => {
    generation++;
    activeDownload?.abort();
    document.removeEventListener('selectionchange', selectionChanged);
    for (const url of objectUrls) URL.revokeObjectURL(url);
});
</script>
