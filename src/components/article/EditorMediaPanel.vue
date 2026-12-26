<template>
    <section aria-labelledby="editor-media-title">
        <h2 id="editor-media-title">Медиатека</h2>
        <p>Изображения можно вставить в черновик. Видны только в закрытом предпросмотре.</p>
        <button
            type="button"
            class="button button--outline"
            :aria-expanded="open"
            ref="mediaToggle"
            aria-controls="editor-media-content"
            :aria-disabled="uploading"
            @click="toggle"
        >
            {{ open ? 'Скрыть медиатеку' : 'Открыть медиатеку' }}
        </button>
        <div v-if="open" id="editor-media-content">
            <form
                v-if="manage"
                class="media-upload"
                :aria-busy="uploading"
                @submit.prevent="uploadImage"
            >
                <label for="editor-media-file">Файл медиатеки</label>
                <input
                    id="editor-media-file"
                    ref="fileInput"
                    type="file"
                    accept="image/png,image/jpeg,image/webp,application/pdf"
                    aria-describedby="editor-media-upload-limit"
                    :disabled="uploading || uploadUnknown"
                    @change="chooseFile"
                />
                <p id="editor-media-upload-limit">
                    Один PNG, JPEG, WebP или закрытый PDF, не больше 4 МиБ.
                </p>
                <button
                    class="button button--outline"
                    ref="uploadButton"
                    type="submit"
                    :aria-disabled="uploading || !file || uploadUnknown"
                >
                    Загрузить в медиатеку
                </button>
            </form>
            <p v-if="uploading" role="status">Загружаем файл…</p>
            <p v-else-if="uploadNotice" role="status">{{ uploadNotice }}</p>
            <AsyncState
                v-if="uploadError"
                type="error"
                title="Загрузка не подтверждена"
                :message="uploadError"
                :action-label="uploadUnknown ? 'Обновить список файлов' : ''"
                @action="refreshMediaList"
            />
            <form class="media-upload" @submit.prevent="refreshMediaList">
                <label for="media-search">Поиск по имени, источнику, правообладателю</label>
                <input id="media-search" v-model="search" maxlength="120" />
                <button class="button button--outline" :disabled="loading">Найти</button>
            </form>
            <LoadingSkeleton v-if="loading && !rows.length" :rows="2" label="Загрузка медиатеки" />
            <AsyncState
                v-if="listError"
                type="error"
                title="Не удалось загрузить медиатеку"
                :action-label="before === null ? 'Повторить' : ''"
                @action="loadPage"
            />
            <AsyncState v-else-if="!loading && !rows.length" title="В медиатеке пока нет файлов" />
            <ul v-if="rows.length" ref="mediaList" class="media-list">
                <li v-for="row in rows" :key="row.id">
                    <button
                        v-if="canPreview(row) || isPdf(row)"
                        type="button"
                        class="button button--outline"
                        :data-media-id="row.id"
                        :aria-pressed="selected?.id === row.id"
                        @click="selectAsset(row)"
                    >
                        {{ row.name }}
                    </button>
                    <span v-else>{{ row.name }} (без предпросмотра)</span>
                </li>
            </ul>
            <button
                v-if="before !== null"
                ref="mediaMore"
                type="button"
                class="button button--outline"
                :aria-disabled="loading"
                @click="loadPage"
            >
                {{
                    loading
                        ? 'Загружаем…'
                        : listError
                        ? 'Повторить загрузку файлов'
                        : 'Показать ещё файлы'
                }}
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
                <img
                    :src="imageUrl"
                    :alt="selected.alt_text || ''"
                    :class="{ zoomed: zoom }"
                    @error="imageFailed"
                />
                <figcaption>{{ selected.name }}</figcaption>
                <button class="button button--outline" type="button" @click="zoom = !zoom">
                    {{ zoom ? 'Обычный размер' : 'Увеличить' }}
                </button>
            </figure>
            <div v-if="selected" class="media-upload">
                <a
                    v-if="isPdf(selected)"
                    class="button button--outline"
                    :href="mediaPath + '/' + selected.id + '/download'"
                    download
                    >Скачать закрытый PDF</a
                >
                <p v-if="isPdf(selected)">
                    Оригинал PDF не отображается и не публикуется в статье. Для читательской версии
                    загрузите проверенные изображения страниц.
                </p>
                <label v-if="manage"
                    >Альтернативный текст файла<input v-model="metadata.alt_text" maxlength="300"
                /></label>
                <label v-if="manage"
                    >Правообладатель<input v-model="metadata.rights_holder" maxlength="500"
                /></label>
                <label v-if="manage"
                    >Источник<input v-model="metadata.source_note" maxlength="500"
                /></label>
                <button
                    v-if="manage"
                    type="button"
                    class="button button--outline"
                    :disabled="metadataBusy"
                    @click="saveMetadata"
                >
                    Сохранить сведения файла
                </button>
                <button
                    type="button"
                    class="button button--outline"
                    :disabled="metadataBusy"
                    @click="loadUsage"
                >
                    Проверить использование
                </button>
                <p v-if="usage" role="status">
                    {{
                        Object.values(usage).some(Boolean)
                            ? 'Файл используется в материалах или их истории.'
                            : 'Ссылок на файл не найдено.'
                    }}
                </p>
                <button
                    v-if="manage && usage && !Object.values(usage).some(Boolean)"
                    type="button"
                    class="button button--outline"
                    :disabled="metadataBusy"
                    @click="deleteAsset"
                >
                    Удалить неиспользуемый файл
                </button>
                <ul v-if="usage && Object.values(usage).some(Boolean)">
                    <li v-for="(label, key) in usageLabels" :key="key" v-show="usage[key]">
                        {{ label }}
                    </li>
                </ul>
                <p v-if="metadataNotice" role="status">{{ metadataNotice }}</p>
                <p v-if="metadataError" role="alert">{{ metadataError }}</p>
            </div>
            <div v-if="imageUrl && selected && coverEnabled" class="media-upload">
                <button
                    type="button"
                    class="button button--outline"
                    :disabled="!canChangeCover"
                    @click="$emit('select-cover', selected.id)"
                >
                    {{ coverId === selected.id ? 'Текущая обложка' : 'Выбрать обложкой материала' }}
                </button>
                <button
                    v-if="coverId"
                    type="button"
                    class="button button--outline"
                    :disabled="!canChangeCover"
                    @click="$emit('select-cover', null)"
                >
                    Убрать обложку
                </button>
                <p>Обложка появится на сайте только после публикации сохранённой версии.</p>
            </div>
            <div v-if="imageUrl && selected && !libraryOnly" class="media-upload">
                <label for="editor-media-alt">Альтернативный текст</label>
                <input
                    id="editor-media-alt"
                    v-model="alt"
                    maxlength="300"
                    :disabled="editDisabled"
                />
                <label for="editor-media-caption">Подпись под иллюстрацией (необязательно)</label>
                <input
                    id="editor-media-caption"
                    v-model="caption"
                    :maxlength="DRAFT_IMAGE_CAPTION_LIMIT"
                    :disabled="editDisabled || captionUnavailable"
                    aria-describedby="editor-media-caption-hint"
                />
                <p id="editor-media-caption-hint">
                    {{
                        captionUnavailable
                            ? 'Уточните место вставки в исходном тексте: это изображение повторяется или входит в составной блок.'
                            : 'Подпись видна читателю. Альтернативный текст описывает само изображение.'
                    }}
                </p>
                <p v-if="!imageAttached && imageLimitReached">
                    В черновике не больше {{ DRAFT_IMAGE_PLACEMENT_LIMIT }} вставок изображений.
                </p>
                <button
                    v-if="imageAttached"
                    type="button"
                    class="button button--outline"
                    :disabled="editDisabled || attachedAlt === null || alt === attachedAlt"
                    @click="saveImageAlt"
                >
                    Применить альтернативный текст
                </button>
                <button
                    v-if="imageAttached"
                    type="button"
                    class="button button--outline"
                    :disabled="
                        editDisabled || captionUnavailable || caption.trim() === attachedCaption
                    "
                    @click="saveImageCaption"
                >
                    Применить подпись
                </button>
                <button
                    v-if="pairAction"
                    type="button"
                    class="button button--outline"
                    :disabled="editDisabled"
                    @click="changeImagePair"
                >
                    {{
                        pairAction === 'pair'
                            ? 'Объединить со следующей иллюстрацией'
                            : 'Разъединить иллюстрации'
                    }}
                </button>
                <template v-if="!imageAttached">
                    <p v-if="!hasParagraphPosition" class="muted">
                        Чтобы вставить изображение в середину статьи, поставьте курсор в обычном
                        абзаце текста.
                    </p>
                    <button
                        v-else
                        type="button"
                        class="button button--outline"
                        :aria-disabled="attachmentDisabled"
                        @click="toggleAttachment(true)"
                    >
                        Вставить после абзаца
                    </button>
                </template>
                <button
                    type="button"
                    class="button button--outline"
                    :aria-disabled="attachmentDisabled"
                    @click="toggleAttachment(false)"
                >
                    {{ imageAttached ? 'Убрать из черновика' : 'Вставить в конец черновика' }}
                </button>
            </div>
        </div>
    </section>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue';
import AsyncState from '@/components/ui/AsyncState.vue';
import LoadingSkeleton from '@/components/ui/LoadingSkeleton.vue';

import {
    DRAFT_IMAGE_CAPTION_LIMIT,
    DRAFT_IMAGE_PLACEMENT_LIMIT,
    draftImageAlt,
    draftImageCaption,
    draftImagePairAction,
    hasDraftImage,
    draftImageLimitReached
} from '@/domain/editor-blocks.mjs';

const props = defineProps({
    request: { type: Function, required: true },
    draftContent: { type: String, required: true },
    editDisabled: { type: Boolean, default: false },
    hasParagraphPosition: { type: Boolean, default: false },
    libraryOnly: { type: Boolean, default: false },
    manage: { type: Boolean, default: true },
    coverEnabled: { type: Boolean, default: false },
    coverId: { type: String, default: null },
    canChangeCover: { type: Boolean, default: false }
});
const emit = defineEmits([
    'session-expired',
    'insert-image',
    'remove-image',
    'update-image-alt',
    'update-image-caption',
    'toggle-image-pair',
    'select-cover'
]);
const alt = ref('');
const caption = ref('');
const mediaPath = '/api/editor/media';
const idPattern = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;
const maxBytes = 4 * 1024 * 1024;
const imageTypes = ['image/png', 'image/jpeg', 'image/webp'];
const uploadTypes = [...imageTypes, 'application/pdf'];
const search = ref('');
const zoom = ref(false);
const metadata = ref({ alt_text: '', rights_holder: '', source_note: '' });
const metadataBusy = ref(false);
const metadataNotice = ref('');
const metadataError = ref('');
const usage = ref(null);
const usageLabels = {
    articles: 'Текущие материалы',
    draft_history: 'История черновиков',
    published_history: 'История публикаций',
    snapshots: 'Публичные копии',
    category_covers: 'Обложки рубрик',
    page_blocks: 'Блоки страниц'
};
const isPdf = row => row && !row.is_public && row.mime_type === 'application/pdf';
const uploadErrors = {
    403: 'Сейчас нет доступа к загрузке.',
    409: 'Закрытая медиатека заполнена.',
    413: 'Изображение превышает 4 МиБ.',
    415: 'Допустимы PNG, JPEG, WebP и PDF.',
    422: 'Проверьте имя, формат и размеры изображения.',
    429: 'Загрузка занята. Попробуйте позже.'
};
const fileInput = ref(null);
const uploadButton = ref(null);
const file = ref(null);
const uploading = ref(false);
const uploadError = ref('');
const uploadNotice = ref('');
const uploadUnknown = ref(false);
let uploadController;
const open = ref(false);
const mediaToggle = ref(null);
const mediaList = ref(null);
const mediaMore = ref(null);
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

const validRow = row =>
    typeof row?.id === 'string' &&
    idPattern.test(row.id) &&
    typeof row.name === 'string' &&
    typeof row.is_public === 'boolean';

const canPreview = row =>
    !row.is_public &&
    imageTypes.includes(row.mime_type) &&
    Number.isSafeInteger(row.size_bytes) &&
    row.size_bytes > 0 &&
    row.size_bytes <= maxBytes;

const attachedAlt = computed(() =>
    selected.value ? draftImageAlt(props.draftContent, selected.value.id) : null
);
const imageAttached = computed(() =>
    selected.value ? hasDraftImage(props.draftContent, selected.value.id) : false
);
const attachedCaption = computed(() =>
    selected.value ? draftImageCaption(props.draftContent, selected.value.id) : null
);
const pairAction = computed(() =>
    selected.value && imageAttached.value
        ? draftImagePairAction(props.draftContent, selected.value.id)
        : null
);
function changeImagePair() {
    if (pairAction.value && !props.editDisabled) emit('toggle-image-pair', selected.value.id);
}
const captionUnavailable = computed(() => imageAttached.value && attachedCaption.value === null);
watch(attachedCaption, value => {
    caption.value = value ?? '';
});
watch(attachedAlt, value => {
    if (value !== null) alt.value = value;
});

function saveImageAlt() {
    if (
        !selected.value ||
        props.editDisabled ||
        attachedAlt.value === null ||
        alt.value === attachedAlt.value
    )
        return;
    emit('update-image-alt', selected.value.id, alt.value);
}
function saveImageCaption() {
    if (
        !selected.value ||
        props.editDisabled ||
        captionUnavailable.value ||
        !imageAttached.value ||
        caption.value.trim() === attachedCaption.value
    )
        return;
    emit('update-image-caption', selected.value.id, caption.value);
}
const imageLimitReached = computed(() => draftImageLimitReached(props.draftContent));
const attachmentDisabled = computed(
    () =>
        props.editDisabled ||
        (imageAttached.value ? attachedAlt.value === null : imageLimitReached.value)
);

function toggleAttachment(afterParagraph) {
    if (
        !selected.value ||
        attachmentDisabled.value ||
        (afterParagraph && !props.hasParagraphPosition)
    )
        return;
    if (imageAttached.value) emit('remove-image', selected.value.id);
    else emit('insert-image', selected.value.id, alt.value, caption.value, afterParagraph);
}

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
    uploadController?.abort();
    file.value = null;
    uploading.value = uploadUnknown.value = false;
    uploadError.value = uploadNotice.value = '';
    releaseImage();
    loading.value = listError.value = false;
    rows.value = [];
    before.value = null;
}

function toggle() {
    if (uploading.value) return;
    if (open.value) return close();
    open.value = true;
    return loadPage();
}

async function loadPage() {
    if (!open.value || loading.value) return;
    const cursor = before.value;
    const params = new URLSearchParams();
    if (cursor !== null) params.set('before', cursor);
    if (search.value.trim()) params.set('q', search.value.trim());
    const query = params.size ? '?' + params : '';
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
            items.some(row => !validRow(row))
        ) {
            throw new Error('Invalid media list');
        }
        const trigger = mediaMore.value;
        const continueWithKeyboard = cursor !== null && trigger === document.activeElement;
        const unique = new Map(rows.value.map(row => [row.id, row]));
        const firstNew = continueWithKeyboard
            ? items.find(row => !unique.has(row.id) && canPreview(row))
            : null;
        for (const row of items) unique.set(row.id, row);
        rows.value = [...unique.values()];
        before.value = next;
        if (continueWithKeyboard) {
            await nextTick();
            if (
                !signal.aborted &&
                (document.activeElement === trigger || document.activeElement === document.body)
            ) {
                const firstButton = firstNew
                    ? mediaList.value?.querySelector('[data-media-id="' + firstNew.id + '"]')
                    : null;
                (firstButton || mediaMore.value || mediaToggle.value)?.focus();
            }
        }
        return true;
    } catch {
        if (!signal.aborted) listError.value = true;
    } finally {
        if (!signal.aborted) loading.value = false;
    }
}

function chooseFile(event) {
    file.value = null;
    uploadError.value = uploadNotice.value = '';
    const candidate = event.target.files?.[0];
    if (!candidate) return;
    if (!uploadTypes.includes(candidate.type) || candidate.size < 1 || candidate.size > maxBytes) {
        uploadError.value = 'Выберите PNG, JPEG, WebP или PDF размером не больше 4 МиБ.';
        event.target.value = '';
        return;
    }
    file.value = candidate;
}

function clearFile() {
    file.value = null;
    if (fileInput.value) fileInput.value.value = '';
}

async function refreshMediaList() {
    listController?.abort();
    loading.value = false;
    before.value = null;
    rows.value = [];
    if (await loadPage()) {
        uploadUnknown.value = false;
        uploadError.value = '';
    }
}

async function uploadImage() {
    if (!open.value || uploading.value || uploadUnknown.value || !file.value) return;
    const candidate = file.value;
    const trigger = uploadButton.value;
    const continueToPreview = trigger === document.activeElement;
    const { signal } = (uploadController = new AbortController());
    uploading.value = true;
    uploadError.value = uploadNotice.value = '';
    try {
        const { status, body } = await props.request(mediaPath, 'POST', candidate, signal, null, {
            'Content-Type': candidate.type,
            'X-Logos-Filename': encodeURIComponent(candidate.name)
        });
        if (signal.aborted) return;
        if (status === 401) return emit('session-expired');
        if (uploadErrors[status]) {
            uploadError.value = uploadErrors[status];
            return;
        }
        if (status !== 201 || !validRow(body) || (!canPreview(body) && !isPdf(body))) {
            throw new Error('Unconfirmed upload');
        }
        rows.value = [body, ...rows.value.filter(row => row.id !== body.id)];
        clearFile();
        uploadNotice.value = 'Файл добавлен в закрытую медиатеку.';
        if (continueToPreview) {
            await nextTick();
            if (!signal.aborted && document.activeElement === trigger) {
                const added = mediaList.value?.querySelector('[data-media-id="' + body.id + '"]');
                added?.focus();
                void selectAsset(body);
            }
        }
    } catch {
        if (signal.aborted) return;
        clearFile();
        uploadUnknown.value = true;
        uploadError.value =
            'Сервер не подтвердил загрузку. Обновите список, прежде чем отправлять файл снова.';
    } finally {
        if (!signal.aborted) uploading.value = false;
    }
}

function chooseMetadata(row) {
    metadata.value = {
        alt_text: row.alt_text || '',
        rights_holder: row.rights_holder || '',
        source_note: row.source_note || ''
    };
    metadataNotice.value = metadataError.value = '';
    usage.value = null;
    zoom.value = false;
}
function selectAsset(row) {
    if (metadataBusy.value) return;
    if (isPdf(row)) {
        releaseImage();
        selected.value = row;
        chooseMetadata(row);
        return;
    }
    return showImage(row);
}
async function metadataOperation(suffix, method, payload) {
    if (!selected.value || metadataBusy.value) return null;
    const id = selected.value.id;
    metadataBusy.value = true;
    metadataError.value = metadataNotice.value = '';
    try {
        const { status, body } = await props.request(
            mediaPath + '/' + id + suffix,
            method,
            payload
        );
        if (status === 401) {
            emit('session-expired');
            return null;
        }
        if (status !== 200 || !body)
            throw new Error(
                status === 409
                    ? 'Файл используется или изменён. Обновите список.'
                    : 'Операция не подтверждена.'
            );
        return selected.value?.id === id ? body : null;
    } catch (failure) {
        metadataError.value = failure.message;
        return null;
    } finally {
        metadataBusy.value = false;
    }
}
async function saveMetadata() {
    const row = selected.value;
    const result = await metadataOperation('/metadata', 'PUT', {
        ...metadata.value,
        expected_version: row.metadata_version
    });
    if (result) {
        selected.value = result;
        rows.value = rows.value.map(item => (item.id === result.id ? result : item));
        chooseMetadata(result);
        metadataNotice.value = 'Сведения сохранены.';
    }
}
async function loadUsage() {
    const result = await metadataOperation('/usage', 'GET');
    if (result) usage.value = result;
}
async function deleteAsset() {
    const row = selected.value;
    if (!window.confirm('Удалить неиспользуемый файл? Сервер повторно проверит все ссылки.'))
        return;
    const result = await metadataOperation('/remove', 'DELETE', {
        expected_version: row.metadata_version
    });
    if (result?.deleted) {
        releaseImage();
        selected.value = null;
        usage.value = null;
        await refreshMediaList();
        metadataNotice.value = 'Файл удалён.';
    }
}
async function showImage(row) {
    if (!open.value || !row || !canPreview(row)) return;
    releaseImage();
    selected.value = row;
    chooseMetadata(row);
    alt.value = attachedAlt.value ?? (typeof row.alt_text === 'string' ? row.alt_text : '');
    caption.value = attachedCaption.value ?? '';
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
.media-upload {
    display: grid;
    justify-items: start;
    gap: 0.5rem;
    margin: 1rem 0;
}
.media-upload input {
    max-width: 100%;
    min-width: 0;
}
.media-upload p {
    margin: 0;
}
.media-upload button[aria-disabled='true'] {
    opacity: 0.6;
    cursor: not-allowed;
}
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
.zoomed {
    width: auto !important;
    max-width: none !important;
    max-height: none !important;
}
figure {
    overflow: auto;
    max-width: 100%;
}
</style>
