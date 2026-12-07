<template>
    <section aria-labelledby="editor-media-title">
        <h2 id="editor-media-title">Медиатека</h2>
        <p>Изображения здесь не прикрепляются к статье и не публикуются.</p>
        <button
            type="button"
            class="button button--outline"
            :aria-expanded="open"
            aria-controls="editor-media-content"
            @click="toggle"
        >
            {{ open ? 'Скрыть медиатеку' : 'Открыть медиатеку' }}
        </button>
        <div v-if="open" id="editor-media-content">
            <LoadingSkeleton v-if="loading && !rows.length" :rows="2" label="Загрузка медиатеки" />
            <AsyncState
                v-if="listError"
                type="error"
                title="Не удалось загрузить медиатеку"
                action-label="Повторить"
                @action="loadPage"
            />
            <AsyncState v-else-if="!loading && !rows.length" title="В медиатеке пока нет файлов" />
            <ul v-if="rows.length" class="media-list">
                <li v-for="row in rows" :key="row.id">
                    <button
                        v-if="canPreview(row)"
                        type="button"
                        class="button button--outline"
                        :aria-pressed="selected?.id === row.id"
                        @click="showImage(row)"
                    >
                        {{ row.name }}
                    </button>
                    <span v-else>{{ row.name }} (без предпросмотра)</span>
                </li>
            </ul>
            <button
                v-if="before !== null && !listError"
                type="button"
                class="button button--outline"
                :disabled="loading"
                @click="loadPage"
            >
                {{ loading ? 'Загружаем…' : 'Показать ещё файлы' }}
            </button>
            <LoadingSkeleton v-if="imageLoading" :rows="2" label="Загрузка изображения" />
            <AsyncState
                v-else-if="imageError"
                type="error"
                title="Не удалось открыть изображение"
                action-label="Повторить просмотр"
                @action="showImage(selected)"
            />
            <figure v-else-if="imageUrl && selected">
                <img :src="imageUrl" :alt="selected.alt_text || ''" @error="imageFailed" />
                <figcaption>{{ selected.name }}</figcaption>
            </figure>
        </div>
    </section>
</template>

<script setup>
import { onBeforeUnmount, ref } from 'vue';
import AsyncState from '@/components/ui/AsyncState.vue';
import LoadingSkeleton from '@/components/ui/LoadingSkeleton.vue';

const props = defineProps({ request: { type: Function, required: true } });
const emit = defineEmits(['session-expired']);
const mediaPath = '/api/editor/media';
const idPattern = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;
const maxBytes = 4 * 1024 * 1024;
const open = ref(false);
const rows = ref([]);
const before = ref(null);
const loading = ref(false);
const listError = ref(false);
const selected = ref(null);
const imageUrl = ref('');
const imageLoading = ref(false);
const imageError = ref(false);
let listController;
let imageController;

const canPreview = row =>
    !row.is_public &&
    ['image/png', 'image/jpeg'].includes(row.mime_type) &&
    Number.isSafeInteger(row.size_bytes) &&
    row.size_bytes > 0 &&
    row.size_bytes <= maxBytes;

function releaseImage() {
    imageController?.abort();
    if (imageUrl.value) URL.revokeObjectURL(imageUrl.value);
    imageUrl.value = '';
    imageLoading.value = imageError.value = false;
    selected.value = null;
}

function close() {
    open.value = false;
    listController?.abort();
    releaseImage();
    loading.value = listError.value = false;
    rows.value = [];
    before.value = null;
}

function toggle() {
    if (open.value) return close();
    open.value = true;
    return loadPage();
}

async function loadPage() {
    if (!open.value || loading.value) return;
    const cursor = before.value;
    const query = cursor === null ? '' : '?' + new URLSearchParams({ before: cursor });
    const { signal } = (listController = new AbortController());
    loading.value = true;
    listError.value = false;
    try {
        const { status, body } = await props.request(mediaPath + query, 'GET', undefined, signal);
        if (signal.aborted) return;
        if (status === 401) return emit('session-expired');
        const items = body?.items;
        const next = body?.next_before;
        if (
            status !== 200 ||
            !Array.isArray(items) ||
            items.length > 20 ||
            (next !== null &&
                (typeof next !== 'string' ||
                    next.length > 100 ||
                    !next ||
                    !items.length ||
                    next === cursor)) ||
            items.some(
                row =>
                    typeof row?.id !== 'string' ||
                    !idPattern.test(row.id) ||
                    typeof row.name !== 'string' ||
                    typeof row.is_public !== 'boolean'
            )
        ) {
            throw new Error('Invalid media list');
        }
        const unique = new Map(rows.value.map(row => [row.id, row]));
        for (const row of items) unique.set(row.id, row);
        rows.value = [...unique.values()];
        before.value = next;
    } catch {
        if (!signal.aborted) listError.value = true;
    } finally {
        if (!signal.aborted) loading.value = false;
    }
}

async function showImage(row) {
    if (!open.value || !row || !canPreview(row)) return;
    releaseImage();
    selected.value = row;
    imageLoading.value = true;
    const { signal } = (imageController = new AbortController());
    try {
        const { status, body } = await props.request(
            mediaPath + '/' + encodeURIComponent(row.id) + '/preview',
            'GET',
            undefined,
            signal,
            async response => {
                if (
                    response.headers.get('Content-Type') !== row.mime_type ||
                    response.headers.get('Content-Length') !== String(row.size_bytes)
                ) {
                    await response.body?.cancel();
                    throw new Error('Unexpected image headers');
                }
                const blob = await response.blob();
                if (blob.size !== row.size_bytes) throw new Error('Unexpected image size');
                return blob;
            }
        );
        if (signal.aborted) return;
        if (status === 401) return emit('session-expired');
        if (status !== 200) throw new Error('Image unavailable');
        imageUrl.value = URL.createObjectURL(body);
    } catch {
        if (!signal.aborted) imageError.value = true;
    } finally {
        if (!signal.aborted) imageLoading.value = false;
    }
}

function imageFailed() {
    if (!imageUrl.value) return;
    URL.revokeObjectURL(imageUrl.value);
    imageUrl.value = '';
    imageError.value = true;
}

onBeforeUnmount(close);
</script>

<style scoped>
.media-list {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.6rem;
    padding: 0;
    list-style: none;
    overflow-wrap: anywhere;
}
.media-list li,
.media-list button {
    max-width: 100%;
    white-space: normal;
    overflow-wrap: anywhere;
}
figure {
    margin: 1rem 0 0;
    overflow-wrap: anywhere;
}
figure img {
    display: block;
    max-width: 100%;
    max-height: 24rem;
    object-fit: contain;
}
</style>
