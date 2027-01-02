<template>
    <dialog
        ref="dialog"
        class="article-import"
        aria-labelledby="article-import-title"
        @cancel.prevent="close"
    >
        <form @submit.prevent="save" class="article-import__form">
            <header class="article-import__header">
                <div>
                    <h2 id="article-import-title">Импорт материала</h2>
                    <p>Одна статья, все изображения. Создаётся только закрытый черновик.</p>
                </div>
                <button
                    type="button"
                    class="button button--outline article-import__close"
                    aria-label="Закрыть"
                    :disabled="working"
                    @click="close"
                >
                    <span aria-hidden="true">×</span>
                </button>
            </header>
            <div v-if="packageMode && !discoveryReady" role="status" class="article-import__body">
                Проверяем полномочия редактора…
                <p v-if="error" role="alert">{{ error }}</p>
                <button
                    v-if="!working"
                    type="button"
                    class="button button--outline"
                    @click="discover"
                >
                    Проверить снова
                </button>
            </div>
            <div v-else class="article-import__body">
                <section aria-label="Подготовленный пакет статьи">
                    <button
                        v-if="!packageMode && !source && !files.length && !attempt && !completedUid"
                        type="button"
                        class="button button--outline"
                        :disabled="working"
                        @click="packageMode = true"
                    >
                        Выбрать подготовленный пакет
                    </button>
                    <template v-if="packageMode">
                        <label v-if="!packageData" class="article-import__field"
                            >Локальная папка подготовленного пакета<input
                                type="file"
                                webkitdirectory
                                multiple
                                :disabled="working || locked"
                                @change="choosePackage"
                        /></label>
                        <p v-if="!packageData" class="article-import__hint">
                            Выберите папку M13.4, не ZIP. Исходный пакет и другие материалы не
                            загружаются.
                        </p>
                        <template v-if="packageData">
                            <label class="article-import__field"
                                >Статья из пакета<select
                                    v-model="selectedPackageKey"
                                    :disabled="working || !!packageUnit || locked || !!completedUid"
                                >
                                    <option value="">Не выбрана</option>
                                    <option
                                        v-for="unit in packageData.units"
                                        :key="unit.key"
                                        :value="unit.key"
                                        :disabled="!unit.articleSupported"
                                    >
                                        {{ unit.title || unit.key }} · {{ unit.format
                                        }}{{
                                            unit.articleSupported ? '' : ' — отдельный этап импорта'
                                        }}
                                    </option>
                                </select></label
                            >
                            <button
                                v-if="!packageUnit"
                                type="button"
                                class="button button--outline"
                                :disabled="working || locked || !selectedPackageKey"
                                @click="selectPackageUnit"
                            >
                                Подготовить выбранную статью
                            </button>
                        </template>
                        <p v-if="packageUnit?.origin.format === 'docx'">
                            Исходный DOCX: {{ formatSize(packageUnit.origin.original_size) }};
                            проверяется строгая серверная конверсия до отдельного сохранения.
                            Оригинальные байты будут сохранены в закрытой квитанции.
                        </p>
                        <p v-if="packageUnit">
                            Ключ документа, вкладки, редакция и исходные файлы зафиксированы
                            манифестом. Выберите адрес и рубрику, проверьте происхождение перед
                            сохранением. Оригинал изображения остаётся в локальном пакете; на
                            сервере хранится проверенная нормализованная копия.
                        </p>
                        <button
                            v-if="!locked && !completedUid"
                            type="button"
                            class="button button--outline"
                            :disabled="working"
                            @click="closePackage"
                        >
                            Отменить выбор пакета
                        </button>
                    </template>
                </section>
                <p v-if="resumeRecord && !attempt" role="status" class="article-import__notice">
                    Есть незавершённый импорт. Выберите тот же текст, заголовок, адрес, рубрику и
                    файлы, чтобы продолжить, либо проверьте статус или отмените импорт.
                </p>
                <p v-if="!discoveryReady && !working" role="status" class="article-import__notice">
                    Не удалось проверить незавершённые импорты аккаунта.
                    <button type="button" class="button button--outline" @click="discover">
                        Проверить снова
                    </button>
                </p>
                <div class="article-import__grid">
                    <label class="article-import__field"
                        >Название статьи
                        <input
                            ref="titleInput"
                            v-model="title"
                            maxlength="255"
                            required
                            :disabled="locked || working || !!completedUid || !!packageUnit"
                        />
                    </label>
                    <label class="article-import__field"
                        >Адрес (slug)
                        <input
                            v-model="slug"
                            maxlength="255"
                            required
                            pattern="[a-z0-9]+(?:-[a-z0-9]+)*"
                            :disabled="locked || working || !!completedUid"
                            @input="slugEdited = true"
                        />
                    </label>
                    <label class="article-import__field article-import__wide"
                        >Рубрика
                        <select
                            v-model="categoryId"
                            required
                            :disabled="locked || working || !!completedUid"
                        >
                            <option value="" disabled>Выберите рубрику</option>
                            <option v-for="item in categories" :key="item.id" :value="item.id">
                                {{ item.label }}{{ item.visible ? '' : ' (скрыта)' }}
                            </option>
                        </select>
                        <span v-if="!categoryId" class="article-import__hint"
                            >Выберите существующую рубрику для сохранения статьи.</span
                        >
                    </label>
                </div>
                <fieldset
                    :disabled="locked || working || !!completedUid"
                    class="article-import__fieldset"
                >
                    <legend>Содержимое статьи</legend>
                    <div v-if="!packageMode" class="article-import__source-actions">
                        <label class="article-import__radio"
                            ><input v-model="mode" type="radio" value="html" /> HTML</label
                        >
                        <label class="article-import__radio"
                            ><input v-model="mode" type="radio" value="text" /> Обычный текст</label
                        >
                        <label class="article-import__file">
                            <span>Выбрать HTML/TXT файл</span>
                            <input
                                ref="sourcePicker"
                                type="file"
                                aria-label="Выбрать HTML или текстовый файл"
                                accept=".html,.htm,.txt,text/html,text/plain"
                                @change="readSource"
                            />
                        </label>
                    </div>
                    <label class="article-import__field"
                        >{{ mode === 'html' ? 'HTML статьи' : 'Текст статьи' }}
                        <textarea
                            v-model="source"
                            :readonly="packageMode"
                            rows="8"
                            :placeholder="
                                mode === 'html'
                                    ? '<h2>Заголовок</h2><p>Текст…</p>'
                                    : 'Вставьте текст статьи…'
                            "
                        />
                    </label>
                    <p v-if="!packageMode" class="article-import__hint">
                        Вставьте только статью, без авторских записей и внешней оболочки страницы.
                        HTML до 512 КиБ. В режиме текста строки становятся абзацами.
                    </p>
                </fieldset>
                <fieldset
                    :disabled="locked || working || !!completedUid || packageMode"
                    class="article-import__fieldset"
                >
                    <legend>Иллюстрации</legend>
                    <label
                        v-if="!packageMode"
                        class="article-import__file article-import__image-picker"
                    >
                        <span>Выбрать все изображения</span>
                        <input
                            ref="imagePicker"
                            type="file"
                            multiple
                            accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp"
                            aria-label="Выбрать все изображения"
                            @change="selectFiles"
                        />
                    </label>
                    <p v-if="!packageMode" class="article-import__hint">
                        {{ files.length }} выбрано. JPEG, PNG или WebP, до 48 изображений, 4 МиБ
                        каждое и 64 МиБ исходных файлов всего. Имена в HTML должны точно
                        соответствовать именам файлов (<code>src="image.jpg"</code> или
                        <code>src="media/image.jpg"</code>).
                    </p>
                    <button
                        v-if="files.length && !packageMode"
                        type="button"
                        class="button button--outline"
                        @click="clearFiles"
                    >
                        Очистить изображения
                    </button>
                    <ul
                        v-if="files.length"
                        class="article-import__files"
                        aria-label="Выбранные изображения"
                    >
                        <li v-for="(file, index) in files" :key="index">
                            {{ file.name }} · {{ formatSize(file.size) }}
                        </li>
                    </ul>
                </fieldset>
                <section
                    v-if="source || files.length"
                    class="article-import__preview"
                    aria-label="Проверка материала"
                >
                    <h3>Проверка и сопоставление</h3>
                    <ul v-if="plan.errors.length" class="article-import__errors" role="alert">
                        <li v-for="(message, index) in plan.errors" :key="index">{{ message }}</li>
                    </ul>
                    <template v-if="plan.summary">
                        <p>
                            {{ plan.summary.headings }} заголовков ·
                            {{ plan.summary.tables }} таблиц · {{ plan.summary.figures }} фигур ·
                            {{ plan.summary.citations }} источников ·
                            {{ plan.summary.anchors }} якорей ·
                            {{ formatSize(plan.summary.bytes) }} HTML
                        </p>
                        <p
                            v-if="plan.summary.privateLinks"
                            role="status"
                            class="article-import__notice"
                        >
                            В статье {{ plan.summary.privateLinks }} ссылок Google Docs/Drive. Они
                            сохраняются в закрытом черновике; доступ не проверялся. Перед
                            публикацией проверьте, что ссылки предназначены для читателей.
                        </p>
                        <p v-if="plan.summary.excerpt" class="article-import__excerpt">
                            {{ plan.summary.excerpt }}
                        </p>
                        <ul
                            v-if="plan.matches.length"
                            class="article-import__matches"
                            aria-label="Сопоставление изображений"
                        >
                            <li v-for="item in plan.matches" :key="item.key">
                                <span>{{ item.name }}</span
                                ><strong>{{ item.file ? 'Файл выбран' : 'Нет файла' }}</strong>
                            </li>
                        </ul>
                    </template>
                </section>
                <section v-if="packageUnit" aria-label="Проверка происхождения статьи">
                    <button
                        v-if="!attempt && !completedUid"
                        type="button"
                        class="button button--outline"
                        :disabled="working || !validFields"
                        @click="previewOrigin"
                    >
                        Проверить происхождение без сохранения
                    </button>
                    <template v-if="originPlan">
                        <p v-if="originPlan.value.state === 'new'" role="status">
                            Новый источник. Черновик будет создан только после отдельного
                            подтверждения.
                        </p>
                        <p v-else-if="originPlan.value.state === 'already_imported'" role="status">
                            Этот точный исходник уже импортирован. Историческая редакция 1; текущая
                            {{ originPlan.value.current_version }}. Повтор не создаст дубликат.
                        </p>
                        <p v-else role="alert">
                            Этот источник уже связан с другой редакцией или данными. Ничего не будет
                            заменено автоматически. Для изменения существующей статьи используйте
                            отдельное авторское редактирование.
                        </p>
                        <button
                            v-if="originPlan.value.state === 'already_imported' && !attempt"
                            type="button"
                            class="button button--primary"
                            :disabled="working"
                            @click="openKnownOrigin"
                        >
                            Открыть найденную статью
                        </button>
                        <button
                            v-if="
                                originPlan.value.state === 'already_imported' &&
                                packageUnit.origin.format === 'docx' &&
                                !attempt
                            "
                            type="button"
                            class="button button--outline"
                            :disabled="working"
                            @click="downloadKnownDocx"
                        >
                            Скачать исходный DOCX
                        </button>
                    </template>
                </section>
                <div
                    v-if="status || working || phase"
                    role="status"
                    aria-live="polite"
                    class="article-import__progress"
                >
                    <p>{{ progressText }}</p>
                    <progress
                        v-if="status && status.images.length"
                        :value="uploadedCount"
                        :max="status.images.length"
                        aria-label="Загруженные изображения"
                    />
                    <ul
                        v-if="status?.images.length"
                        class="article-import__matches"
                        aria-label="Состояние загрузки изображений"
                    >
                        <li v-for="item in status.images" :key="item.key">
                            <span>{{ nameForKey(item.key) }}</span
                            ><strong>{{
                                item.status === 'uploaded' ? 'Загружено' : 'Ожидает'
                            }}</strong>
                        </li>
                    </ul>
                </div>
                <p v-if="storageWarning" class="article-import__notice" role="status">
                    Браузер не сохраняет указатель на импорт. Не закрывайте вкладку до подтверждения
                    результата.
                </p>
                <p v-if="error" class="article-import__errors" role="alert">{{ error }}</p>
            </div>
            <footer v-if="!packageMode || discoveryReady" class="article-import__footer">
                <button
                    v-if="(attempt || resumeRecord) && !completedUid"
                    type="button"
                    class="button button--outline"
                    :disabled="working"
                    @click="discard"
                >
                    Отменить импорт
                </button>
                <button
                    v-if="(attempt || resumeRecord) && !completedUid"
                    type="button"
                    class="button button--outline"
                    :disabled="working"
                    @click="correct"
                >
                    Исправить данные
                </button>
                <button
                    v-if="resumeRecord && !attempt && !completedUid"
                    type="button"
                    class="button button--outline"
                    :disabled="working"
                    @click="checkResume"
                >
                    Проверить состояние
                </button>
                <button
                    v-if="completedUid"
                    type="button"
                    class="button button--primary"
                    :disabled="working"
                    @click="openCompleted"
                >
                    Открыть черновик
                </button>
                <button
                    v-else
                    type="submit"
                    class="button button--primary"
                    :disabled="working || !canSave"
                >
                    {{
                        working
                            ? 'Обрабатываем…'
                            : attempt || resumeRecord
                            ? 'Проверить и продолжить'
                            : 'Создать черновик'
                    }}
                </button>
            </footer>
        </form>
    </dialog>
</template>
<script setup>
import { computed, nextTick, onBeforeUnmount, ref, shallowRef, watch } from 'vue';
import { suggestedEditorSlug } from '@/domain/editor-catalog.mjs';
import {
    buildImportPayload,
    importFingerprint,
    IMPORT_BODY_LIMIT,
    IMPORT_SLUG,
    prepareArticleImport,
    verifyImportStatus,
    expectedOriginFingerprint,
    verifyOriginPlan,
    verifyOriginOriginal,
    verifyDocxPreview,
    verifyDocxStage,
    boundedDocxBytes,
    importDigest,
    DOCX_MIME
} from '@/domain/editor-article-import.mjs';
import { openNoteKit, loadArticleKitUnit } from '@/domain/private-note-package.mjs';

const props = defineProps({
    open: Boolean,
    actor: String,
    allowed: Boolean,
    categories: { type: Array, default: () => [] },
    initialCategory: { type: String, default: '' }
});
const emit = defineEmits([
    'close',
    'complete',
    'session-expired',
    'permission-changed',
    'actor-changed'
]);
const dialog = ref(null),
    titleInput = ref(null),
    sourcePicker = ref(null),
    imagePicker = ref(null);
const title = ref(''),
    slug = ref(''),
    categoryId = ref(''),
    source = ref(''),
    mode = ref('html'),
    slugEdited = ref(false);
const files = shallowRef([]),
    attempt = shallowRef(null),
    resumeRecord = ref(null),
    status = ref(null),
    completedUid = ref(null);
const packageMode = ref(false),
    packageData = shallowRef(null),
    packageUnit = shallowRef(null),
    selectedPackageKey = ref(''),
    originPlan = shallowRef(null);
const working = ref(false),
    phase = ref(''),
    error = ref(''),
    storageWarning = ref(false),
    discoveryReady = ref(false);
let owner = null,
    controller = null,
    operationActor = null,
    generation = 0,
    sourceGeneration = 0;
const STORAGE = 'logos.article-import.pending.v1';
const pointerKey = actor => `${STORAGE}.${actor}`;
const base = '/api/editor/article-imports';
const plan = computed(() =>
    prepareArticleImport(source.value, mode.value, files.value, packageUnit.value?.matches || null)
);
const locked = computed(() => !!attempt.value);
const dirty = computed(
    () =>
        !!(
            title.value.trim() ||
            source.value ||
            files.value.length ||
            attempt.value ||
            resumeRecord.value ||
            completedUid.value
        )
);
const validFields = computed(
    () =>
        props.allowed &&
        props.actor === owner &&
        discoveryReady.value &&
        title.value.trim() &&
        [...title.value.trim()].length <= 255 &&
        slug.value.length <= 255 &&
        IMPORT_SLUG.test(slug.value) &&
        props.categories.some(c => c.id === categoryId.value) &&
        plan.value.content &&
        !plan.value.errors.length
);
const canSave = computed(
    () =>
        props.allowed &&
        props.actor === owner &&
        discoveryReady.value &&
        (attempt.value ||
            (validFields.value &&
                (!packageMode.value ||
                    (packageUnit.value && originPlan.value?.value.state === 'new'))))
);
const uploadedCount = computed(
    () => status.value?.images.filter(i => i.status === 'uploaded').length || 0
);
const progressText = computed(
    () =>
        phase.value ||
        (status.value?.status === 'completed'
            ? 'Черновик сохранён.'
            : `Загружено ${uploadedCount.value} из ${status.value?.images.length || 0}`)
);
const formatSize = value => (value < 1024 ? `${value} Б` : `${(value / 1024).toFixed(1)} КиБ`);
const nameForKey = key => attempt.value?.payload.images.find(i => i.key === key)?.name || key;
watch(title, value => {
    if (!slugEdited.value && !locked.value) slug.value = suggestedEditorSlug(value);
});
watch(
    [title, slug, categoryId, packageUnit],
    () => {
        if (!locked.value) originPlan.value = null;
    },
    { flush: 'sync' }
);

function readPointer(actor) {
    try {
        const value = JSON.parse(sessionStorage.getItem(pointerKey(actor)) || 'null');
        if (
            value?.owner === actor &&
            /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/.test(value.uid) &&
            /^[a-f0-9]{64}$/.test(value.fingerprint)
        )
            return value;
    } catch {
        storageWarning.value = true;
    }
    return null;
}
function writePointer(record) {
    resumeRecord.value = record;
    try {
        sessionStorage.setItem(pointerKey(record.owner), JSON.stringify(record));
    } catch {
        storageWarning.value = true;
    }
}
function clearPointer() {
    try {
        const saved = readPointer(owner);
        if (saved && saved.uid === resumeRecord.value?.uid)
            sessionStorage.removeItem(pointerKey(owner));
    } catch {
        /* No private content is stored. */
    }
    resumeRecord.value = null;
}
function clearForm(clearStored = true) {
    if (clearStored) clearPointer();
    ++sourceGeneration;
    title.value = slug.value = source.value = '';
    categoryId.value = props.initialCategory || '';
    mode.value = 'html';
    slugEdited.value = false;
    files.value = [];
    packageMode.value = false;
    packageData.value = null;
    packageUnit.value = null;
    selectedPackageKey.value = '';
    originPlan.value = null;
    if (sourcePicker.value) sourcePicker.value.value = '';
    if (imagePicker.value) imagePicker.value.value = '';
    attempt.value = status.value = completedUid.value = null;
    resumeRecord.value = null;
    phase.value = error.value = '';
}
function stop() {
    generation++;
    controller?.abort();
    controller = null;
    operationActor = null;
    working.value = false;
}
function changeActor(actor) {
    if (!actor) {
        stop();
        ++sourceGeneration;
        return;
    }
    if (owner !== actor) {
        stop();
        clearForm(false);
        discoveryReady.value = false;
        owner = actor;
        resumeRecord.value = readPointer(actor);
    }
}
watch(
    () => props.actor,
    actor => {
        changeActor(actor);
        if (!actor || !props.allowed) {
            discoveryReady.value = false;
            emit('close');
        }
    },
    { immediate: true, flush: 'sync' }
);
watch(
    () => props.allowed,
    allowed => {
        if (!allowed) {
            discoveryReady.value = false;
            stop();
            emit('close');
        }
    }
);
watch(
    () => props.open,
    async open => {
        await nextTick();
        if (!dialog.value) return;
        if (open && props.allowed && props.actor === owner) {
            if (!dirty.value) categoryId.value = props.initialCategory || '';
            if (packageMode.value) discoveryReady.value = false;
            if (!dialog.value.open) dialog.value.showModal();
            await discover();
            await nextTick();
            if (props.open && !locked.value && !working.value) titleInput.value?.focus();
        } else if (dialog.value.open) dialog.value.close();
    }
);
onBeforeUnmount(stop);
function close() {
    if (!working.value) emit('close');
}
function selectFiles(event) {
    files.value = [...(event.target.files || [])];
    error.value = '';
}
function clearFiles() {
    files.value = [];
    if (imagePicker.value) imagePicker.value.value = '';
    error.value = '';
}
async function readSource(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    const own = ++sourceGeneration,
        actor = owner;
    if (file.size > IMPORT_BODY_LIMIT) {
        error.value = 'Файл текста больше 512 КиБ.';
        return;
    }
    try {
        const value = new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer());
        if (
            own !== sourceGeneration ||
            actor !== owner ||
            props.actor !== actor ||
            locked.value ||
            working.value
        )
            return;
        mode.value = /\.txt$/i.test(file.name) || file.type === 'text/plain' ? 'text' : 'html';
        source.value = value;
        error.value = '';
    } catch {
        if (own === sourceGeneration) error.value = 'Не удалось прочитать файл UTF-8.';
    }
}
function current(token) {
    return (
        token === generation &&
        operationActor !== null &&
        operationActor === owner &&
        props.actor === operationActor &&
        props.allowed &&
        !controller?.signal.aborted
    );
}
async function request(path, token, method = 'GET', payload = null, raw = false) {
    if (!current(token)) throw new Error('Import operation retired');
    const importRequest = path === base || path.startsWith(`${base}/`);
    // Capture the initiator before any asynchronous check. The server requires
    // this frozen identity even if the cookie changes after the last /me.
    const expectedActor = operationActor;
    if (importRequest && method !== 'GET' && !(await confirmActor(token)))
        throw new Error('Import actor changed');
    if (!current(token) || operationActor !== expectedActor)
        throw new Error('Import operation retired');
    const headers = {};
    if (importRequest) headers['X-Logos-Import-Actor'] = expectedActor;
    if (raw) headers['Content-Type'] = payload.type;
    else if (payload !== null) headers['Content-Type'] = 'application/json';
    const response = await fetch(path, {
        method,
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        signal: controller?.signal,
        headers,
        body: raw ? payload : payload !== null ? JSON.stringify(payload) : undefined
    });
    let body = null,
        jsonValid = false;
    if (response.status !== 204) {
        try {
            body = await response.json();
            jsonValid = true;
        } catch {
            /* A write may have committed; reconcile by UID. */
        }
    }
    return { status: response.status, body, jsonValid };
}
function retireActor(token) {
    if (!current(token)) return;
    // A concurrent login cannot inherit this form or cancel its server import.
    // Keep only the original owner's pointer, never delete it as a side effect.
    discoveryReady.value = false;
    stop();
    if (packageMode.value) clearForm(false);
    emit('close');
    emit('actor-changed');
    emit('permission-changed');
}
function denied(response, token) {
    if (!current(token)) return true;
    if (response.status === 409 && response.body?.code === 'import_actor_mismatch') {
        retireActor(token);
        return true;
    }
    if (response.status === 401) {
        if (packageMode.value) {
            discoveryReady.value = false;
            clearForm(false);
        }
        error.value = 'Сеанс истёк. Войдите снова в тот же аккаунт, чтобы продолжить.';
        emit('close');
        emit('session-expired');
        return true;
    }
    if (response.status === 403) {
        if (packageMode.value) {
            discoveryReady.value = false;
            clearForm(false);
        }
        error.value = 'Недостаточно прав для импорта.';
        emit('close');
        emit('permission-changed');
        return true;
    }
    return false;
}
const failureText = result =>
    ({
        import_conflict:
            'Импорт или адрес уже занят. Проверьте состояние; новый черновик не создаётся автоматически.',
        import_incomplete: 'Не все изображения загружены. Повторите проверку.',
        import_quota: 'Недостаточно места в медиатеке. Освободите место или отмените импорт.',
        import_origin_quota: 'Достигнут лимит хранения исходников исследовательских статей.',
        import_docx_unsupported:
            'DOCX содержит неподдерживаемую структуру. Проверьте офлайн-диагностику.',
        import_docx_incomplete: 'Сначала необходимо загрузить проверенный исходный DOCX.',
        import_docx_busy: 'Проверка DOCX занята. Повторите немного позже.',
        import_invalid: 'Сервер отклонил данные. Проверьте разметку, имена и файлы.',
        import_not_found:
            'Состояние импорта недоступно. Повторите тот же запрос либо выберите «Исправить данные» или «Отменить импорт» для безопасной проверки результата.',
        import_cancelled:
            'Импорт уже отменён. Выберите «Исправить данные», чтобы безопасно начать заново.'
    }[result.body?.code] ||
    (result.status === 429
        ? 'Слишком много загрузок. Попробуйте продолжить позже.'
        : 'Не удалось подтвердить результат. Проверьте состояние и продолжите тот же импорт.'));
function acceptStatus(result, uid, keys, token) {
    if (denied(result, token)) return false;
    if (
        ![200, 201].includes(result.status) ||
        !verifyImportStatus(result.body, uid, keys) ||
        !verifyDocxStage(result.body, attempt.value?.payload.origin)
    ) {
        error.value = failureText(result);
        return false;
    }
    status.value = result.body;
    return true;
}
function absent(result) {
    return result.status === 404 && result.body?.code === 'import_not_found';
}
function routeFor(uid) {
    return `${base}/${encodeURIComponent(uid)}`;
}
async function confirmActor(token) {
    const response = await request('/api/editor/me', token);
    if (denied(response, token) || !current(token)) return false;
    const p = response.body;
    if (
        response.status !== 200 ||
        p?.uid !== operationActor ||
        p.role !== 'admin' ||
        !['read', 'create', 'write', 'media_write'].every(v => p.permissions?.includes(v))
    ) {
        error.value = 'Учётная запись или полномочия изменились. Проверьте состояние импорта.';
        retireActor(token);
        return false;
    }
    return true;
}
function readLocalPackage(read, apply, errorMessage) {
    if (working.value || locked.value) return;
    discoveryReady.value = false;
    void run(async token => {
        if (!(await confirmActor(token)) || !current(token)) return;
        let item,
            invalid = false;
        try {
            item = await read();
        } catch {
            invalid = true;
        }
        if (!(await confirmActor(token)) || !current(token)) return;
        discoveryReady.value = true;
        if (invalid) {
            error.value = errorMessage;
            return;
        }
        apply(item);
    });
}
function choosePackage(event) {
    const chosen = [...event.target.files];
    event.target.value = '';
    if (!chosen.length || locked.value || completedUid.value) return;
    readLocalPackage(
        () => openNoteKit(chosen),
        kit => {
            packageData.value = kit;
            selectedPackageKey.value = '';
        },
        'Пакет не прошёл проверку манифеста или файлов. Ничего не загружено.'
    );
}
function selectPackageUnit() {
    if (!packageData.value || packageUnit.value || !selectedPackageKey.value || locked.value)
        return;
    const kit = packageData.value,
        key = selectedPackageKey.value;
    readLocalPackage(
        () => loadArticleKitUnit(kit, key),
        item => {
            packageUnit.value = item;
            title.value = item.title;
            slugEdited.value = false;
            slug.value = suggestedEditorSlug(item.title);
            mode.value = 'html';
            source.value = item.html;
            files.value = item.matches.map(m => m.file);
        },
        'Исходник, канонический текст или иллюстрации не совпали с манифестом.'
    );
}
function closePackage() {
    if (working.value || locked.value || completedUid.value) return;
    if (
        packageUnit.value &&
        !window.confirm('Очистить выбранную статью? Исходный пакет останется на компьютере.')
    )
        return;
    const oldPointer = resumeRecord.value,
        oldStatus = status.value;
    clearForm(false);
    resumeRecord.value = oldPointer;
    status.value = oldStatus;
}
async function requestOriginPlan(payload, token) {
    const packet = { ...payload };
    delete packet.origin_preview_token;
    const fingerprint = await expectedOriginFingerprint(packet);
    const response = await request(base + '/origin-preview', token, 'POST', packet);
    if (denied(response, token) || !current(token)) return null;
    if (!(await confirmActor(token)) || !current(token)) return null;
    if (response.status !== 200 || !verifyOriginPlan(response.body, packet, fingerprint)) {
        error.value =
            response.status === 200
                ? 'Не удалось подтвердить точную квитанцию источника.'
                : failureText(response);
        return null;
    }
    return { packet, fingerprint, value: response.body };
}
async function readOriginReceipt(proof, token) {
    if (proof.value.state !== 'already_imported') return false;
    const uid = proof.value.publication_id;
    const response = await request(
        base + '/origins/' + encodeURIComponent(uid) + '/original',
        token
    );
    if (denied(response, token) || !current(token)) return false;
    if (!(await confirmActor(token)) || !current(token)) return false;
    if (
        response.status !== 200 ||
        !verifyOriginOriginal(response.body, proof.packet, proof.fingerprint, uid)
    ) {
        error.value = 'Исходная квитанция статьи не подтверждена. Не создавайте другой черновик.';
        return false;
    }
    return current(token);
}
async function previewOrigin() {
    if (!validFields.value || !packageUnit.value || locked.value) return;
    await run(async token => {
        originPlan.value = null;
        if (!(await confirmActor(token)) || !current(token)) return;
        const payload = await buildImportPayload({
            uid: resumeRecord.value?.uid || crypto.randomUUID(),
            title: title.value,
            slug: slug.value,
            categoryId: categoryId.value,
            plan: plan.value
        });
        payload.origin = packageUnit.value.origin;
        const result = await requestOriginPlan(payload, token);
        if (!result || !current(token)) return;
        if (payload.origin.format === 'docx' && result.value.state === 'new') {
            const checked = await request(
                base + '/docx-preview',
                token,
                'POST',
                packageUnit.value.docxFile,
                true
            );
            if (denied(checked, token) || !current(token)) return;
            if (!(await confirmActor(token)) || !current(token)) return;
            if (checked.status !== 200) {
                const reason = checked.body?.reason;
                error.value =
                    failureText(checked) +
                    (typeof reason === 'string' && /^[a-z0-9_]{1,80}$/.test(reason)
                        ? ' (' + reason + ')'
                        : '');
                return;
            }
            if (!(await verifyDocxPreview(checked.body, payload))) {
                error.value =
                    'Серверная конверсия DOCX не совпала с исходным проверенным пакетом. Ничего не сохранено.';
                return;
            }
            // Manifest hashing is asynchronous: recheck the same account
            // again immediately before revealing a confirmed new preview.
            if (!(await confirmActor(token)) || !current(token)) return;
        }
        originPlan.value = result;
    });
}
async function openKnownOrigin() {
    if (originPlan.value?.value.state !== 'already_imported' || attempt.value) return;
    await run(async token => {
        const prior = originPlan.value;
        const checked = await requestOriginPlan(prior.packet, token);
        if (
            !checked ||
            checked.value.state !== 'already_imported' ||
            checked.value.publication_id !== prior.value.publication_id ||
            (resumeRecord.value && resumeRecord.value.uid !== checked.value.publication_id)
        ) {
            if (current(token))
                error.value =
                    'Источник или состояние импорта изменились. Проверьте прежнюю квитанцию.';
            return;
        }
        if (!(await readOriginReceipt(checked, token))) return;
        completedUid.value = checked.value.publication_id;
        finishCompleted();
    });
}
async function downloadKnownDocx() {
    if (
        originPlan.value?.value.state !== 'already_imported' ||
        packageUnit.value?.origin.format !== 'docx' ||
        attempt.value
    )
        return;
    await run(async token => {
        const prior = originPlan.value;
        const checked = await requestOriginPlan(prior.packet, token);
        if (
            !checked ||
            checked.value.state !== 'already_imported' ||
            checked.value.publication_id !== prior.value.publication_id ||
            !(await readOriginReceipt(checked, token))
        )
            return;
        const uid = checked.value.publication_id,
            src = checked.packet.origin,
            actor = operationActor;
        if (!(await confirmActor(token)) || !current(token)) return;
        const response = await fetch(
            base + '/origins/' + encodeURIComponent(uid) + '/docx-original',
            {
                credentials: 'same-origin',
                cache: 'no-store',
                redirect: 'error',
                signal: controller?.signal,
                headers: { 'X-Logos-Import-Actor': actor }
            }
        );
        if (!current(token)) return;
        if (response.status !== 200) {
            const result = {
                status: response.status,
                body: await response.json().catch(() => null)
            };
            if (denied(result, token) || !(await confirmActor(token)) || !current(token)) return;
            error.value = 'Не удалось подтвердить скачивание исходного DOCX. Повторите позже.';
            return;
        }
        let blob;
        try {
            if (response.headers.get('X-Logos-Source-Sha256') !== src.source_sha256) throw Error();
            blob = await boundedDocxBytes(response, src.original_size);
            if (
                blob.type !== DOCX_MIME ||
                (await importDigest(await blob.arrayBuffer())) !== src.source_sha256
            )
                throw Error();
        } catch {
            if ((await confirmActor(token)) && current(token))
                error.value =
                    'Размер или контрольная сумма исходного DOCX не совпали. Файл не скачан.';
            return;
        }
        // No await or mutable state between this final owner check and click.
        if (!(await confirmActor(token)) || !current(token) || operationActor !== actor) return;
        const url = URL.createObjectURL(blob),
            a = document.createElement('a');
        a.href = url;
        a.download = 'original-' + uid + '.docx';
        a.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
    });
}
async function completeOriginAttempt(token, uid) {
    const payload = attempt.value?.payload || originPlan.value?.packet;
    if (!payload?.origin) {
        if (packageMode.value) {
            error.value = 'Сначала выберите точный исходник и проверьте его происхождение.';
            return false;
        }
        return true;
    }
    const checked = await requestOriginPlan(payload, token);
    if (
        !checked ||
        checked.value.state !== 'already_imported' ||
        checked.value.publication_id !== uid ||
        !(await readOriginReceipt(checked, token))
    ) {
        if (current(token) && !error.value)
            error.value = 'Сохранение источника не подтверждено. Повторите проверку той же статьи.';
        return false;
    }
    return true;
}
async function completed(token, uid) {
    if (status.value?.status !== 'completed' || !current(token)) return false;
    if (!(await confirmActor(token))) return false;
    if (!(await completeOriginAttempt(token, uid))) return false;
    completedUid.value = uid;
    phase.value = 'Черновик сохранён. Публикация не выполнялась.';
    error.value = '';
    return true;
}
async function run(action) {
    if (working.value || !props.allowed || props.actor !== owner) return;
    working.value = true;
    phase.value = '';
    error.value = '';
    controller = new AbortController();
    operationActor = owner;
    const token = ++generation;
    try {
        await action(token);
    } catch {
        if (current(token))
            error.value = 'Связь прервалась. Проверьте состояние и продолжите этот же импорт.';
    } finally {
        if (token === generation) {
            working.value = false;
            if (error.value) phase.value = '';
            controller = null;
            operationActor = null;
        }
    }
}
async function discover() {
    if (!props.open) return;
    discoveryReady.value = false;
    await run(async token => {
        const result = await request(`${base}/current`, token);
        if (denied(result, token) || !current(token)) return;
        if (
            result.status !== 200 ||
            !result.jsonValid ||
            (result.body !== null &&
                (result.body.status !== 'uploading' ||
                    !verifyImportStatus(result.body, result.body.uid) ||
                    !verifyDocxStage(result.body) ||
                    !/^[a-f0-9]{64}$/.test(result.body.fingerprint || '')))
        ) {
            error.value = 'Не удалось проверить незавершённые импорты. Повторите проверку.';
            return;
        }
        if (!(await confirmActor(token)) || !current(token)) return;
        const found = result.body;
        if (found && !resumeRecord.value && !attempt.value) {
            writePointer({ owner: operationActor, uid: found.uid, fingerprint: found.fingerprint });
            status.value = found;
            phase.value = 'Найден незавершённый импорт. Выберите прежний текст и файлы.';
        } else if (
            found &&
            (resumeRecord.value?.uid !== found.uid ||
                resumeRecord.value?.fingerprint !== found.fingerprint)
        ) {
            // Preserve a possibly completed previous attempt until explicit
            // resolution; never silently replace its UID with another import.
            error.value =
                'В аккаунте есть другой незавершённый импорт. Сначала проверьте или отмените прежний импорт.';
            return;
        }
        discoveryReady.value = true;
    });
}
async function save() {
    if (!canSave.value) return;
    await run(async token => {
        if (!(await confirmActor(token)) || !current(token)) return;
        if (!attempt.value) {
            phase.value = 'Проверяем файлы…';
            const originChecked = originPlan.value;
            const uid = resumeRecord.value?.uid || originChecked?.packet.uid || crypto.randomUUID();
            const nextPlan = plan.value;
            const payload = await buildImportPayload({
                uid,
                title: title.value,
                slug: slug.value,
                categoryId: categoryId.value,
                plan: nextPlan
            });
            if (packageUnit.value) {
                payload.origin = packageUnit.value.origin;
                if (
                    !originChecked ||
                    originChecked.value.state !== 'new' ||
                    (await expectedOriginFingerprint(payload)) !== originChecked.fingerprint
                ) {
                    error.value = 'Сначала подтвердите происхождение точной статьи.';
                    return;
                }
                payload.origin_preview_token = originChecked.value.preview_token;
            }
            const fingerprint = await importFingerprint(payload);
            if (!current(token)) return;
            if (resumeRecord.value && resumeRecord.value.fingerprint !== fingerprint) {
                error.value =
                    'Выбранные данные отличаются от незавершённого импорта. Выберите прежний текст и файлы или явно отмените импорт.';
                phase.value = '';
                return;
            }
            attempt.value = {
                owner: operationActor,
                payload,
                matches: nextPlan.matches,
                docxFile: packageUnit.value?.docxFile || null,
                dispatched: !!resumeRecord.value,
                needsReplay: !!resumeRecord.value
            };
            writePointer({ owner: operationActor, uid, fingerprint });
        }
        const a = attempt.value;
        if (a.owner !== operationActor) {
            retireActor(token);
            return;
        }
        const uid = a.payload.uid,
            keys = a.payload.images.map(i => i.key),
            path = routeFor(uid);
        phase.value = 'Проверяем состояние импорта…';
        let response = null;
        if (a.dispatched) {
            response = await request(path, token);
            if (denied(response, token) || !current(token)) return;
            if (!absent(response) && !acceptStatus(response, uid, keys, token)) return;
            if (absent(response) && a.payload.origin) {
                const prior = await requestOriginPlan(a.payload, token);
                if (!prior) return;
                if (prior.value.state === 'already_imported') {
                    if (
                        prior.value.publication_id !== uid ||
                        !(await readOriginReceipt(prior, token))
                    ) {
                        if (current(token) && !error.value)
                            error.value = 'Найдена другая квитанция; новый черновик не создаётся.';
                        return;
                    }
                    completedUid.value = uid;
                    finishCompleted();
                    return;
                }
                if (prior.value.state !== 'new') {
                    error.value = 'Источник уже связан с другой редакцией; ничего не заменено.';
                    return;
                }
            }
        }
        if (
            !response ||
            absent(response) ||
            (a.needsReplay && status.value?.status === 'uploading')
        ) {
            const alreadyDispatched = a.dispatched;
            a.dispatched = true;
            response = await request(base, token, 'POST', a.payload);
            if (!acceptStatus(response, uid, keys, token)) {
                // A definite first validation rejection may release the form
                // only after a terminal server cancellation. Unknown results
                // require explicit user cancellation and can never clear on 404.
                if (
                    current(token) &&
                    !alreadyDispatched &&
                    [409, 422, 413].includes(response.status)
                ) {
                    const checked = await request(path, token);
                    if (current(token) && absent(checked)) {
                        await terminateImport(token, uid, true);
                    }
                }
                return;
            }
            a.needsReplay = false;
        }
        if (await completed(token, uid)) {
            finishCompleted();
            return;
        }
        if (!current(token) || status.value?.status !== 'uploading') return;
        if (a.payload.origin?.format === 'docx' && !status.value.docx_ready) {
            if (!a.docxFile) {
                error.value = 'Выберите прежний исходный DOCX из точного пакета.';
                return;
            }
            phase.value = 'Загружаем и проверяем исходный DOCX…';
            response = await request(path + '/docx-original', token, 'PUT', a.docxFile, true);
            if (denied(response, token) || !(await confirmActor(token)) || !current(token)) return;
            if (!acceptStatus(response, uid, keys, token)) return;
            if (!status.value.docx_ready) {
                error.value = 'Исходный DOCX не подтверждён; повторите проверку.';
                return;
            }
        }
        for (const match of a.matches) {
            if (!current(token)) return;
            if (status.value.images.find(i => i.key === match.key)?.status === 'uploaded') continue;
            phase.value = `Загружаем ${match.name}…`;
            response = await request(`${path}/images/${match.key}`, token, 'PUT', match.file, true);
            if (!acceptStatus(response, uid, keys, token)) return;
            if (status.value.images.find(i => i.key === match.key)?.status !== 'uploaded') {
                error.value = 'Не удалось подтвердить загрузку файла. Проверьте состояние.';
                return;
            }
        }
        if (!current(token) || status.value.images.some(i => i.status !== 'uploaded')) return;
        phase.value = 'Создаём черновик…';
        response = await request(`${path}/complete`, token, 'POST');
        if (!acceptStatus(response, uid, keys, token)) return;
        if (await completed(token, uid)) finishCompleted();
        else if (current(token) && !error.value)
            error.value = 'Черновик ещё не подтверждён. Проверьте состояние.';
    });
}
async function checkResume() {
    if (!resumeRecord.value) return;
    await run(async token => {
        const uid = resumeRecord.value.uid;
        phase.value = 'Проверяем состояние импорта…';
        const result = await request(routeFor(uid), token);
        if (denied(result, token) || !current(token)) return;
        if (absent(result) && packageMode.value && originPlan.value?.packet) {
            const prior = await requestOriginPlan(originPlan.value.packet, token);
            if (
                prior?.value.state === 'already_imported' &&
                prior.value.publication_id === uid &&
                (await readOriginReceipt(prior, token))
            ) {
                completedUid.value = uid;
                phase.value = 'Найдена точная долговременная квитанция. Откройте статью.';
            } else if (current(token) && !error.value)
                error.value = 'Старая квитанция не подтверждена; прежний идентификатор сохранён.';
            return;
        }
        if (acceptStatus(result, uid, null, token)) {
            if (!(await completed(token, uid)))
                phase.value = 'Выберите прежний текст и файлы, чтобы продолжить.';
        }
    });
}
async function terminateImport(token, uid, keepFields) {
    const result = await request(`${routeFor(uid)}/cancel`, token, 'POST');
    if (denied(result, token) || !current(token)) return;
    if (
        result.status !== 200 ||
        result.body?.uid !== uid ||
        !['cancelled', 'draft_exists'].includes(result.body?.status) ||
        (result.body.status === 'draft_exists' && result.body.publication_id !== uid)
    ) {
        error.value =
            'Не удалось подтвердить отмену. Данные и прежний идентификатор сохранены. Повторите проверку.';
        return;
    }
    if (!(await confirmActor(token)) || !current(token)) return;
    if (result.body.status === 'draft_exists') {
        const payload = attempt.value?.payload || originPlan.value?.packet;
        if (payload?.origin) {
            const checked = await requestOriginPlan(payload, token);
            if (!checked || !current(token)) return;
            if (checked.value.state === 'already_imported') {
                if (
                    checked.value.publication_id !== uid ||
                    !(await readOriginReceipt(checked, token))
                )
                    return;
            } else {
                clearPointer();
                attempt.value = status.value = completedUid.value = null;
                originPlan.value = null;
                error.value =
                    'Черновик с прежним идентификатором существует, но точный источник не подтверждён. Прежний черновик не изменён. Проверьте источник и адрес заново.';
                return;
            }
        } else if (packageMode.value) {
            // A legacy UID alone proves only that an own draft exists, not
            // that the selected package has been imported.
            phase.value = 'Найден прежний черновик; происхождение пакета не подтверждено.';
            error.value =
                'Выберите точную статью и проверьте источник либо откройте прежний черновик отдельно после отмены выбора пакета.';
            return;
        }
        completedUid.value = uid;
        phase.value = 'Черновик уже сохранён. Откройте его, чтобы не создавать дубликат.';
        error.value = '';
        return;
    }
    if (keepFields) {
        clearPointer();
        attempt.value = status.value = completedUid.value = null;
        phase.value = 'Импорт отменён. Исправьте данные и сохраните заново.';
    } else {
        clearForm();
        phase.value = 'Импорт отменён. Можно выбрать другой материал.';
    }
    // The server tombstone permanently retires this UID for this client.
    discoveryReady.value = false;
    // A different pending import may have appeared while resolving this UID.
    // Re-check before allowing any new manifest, preserving typed fields.
    const next = await request(`${base}/current`, token);
    if (denied(next, token) || !current(token)) return;
    if (next.status === 200 && next.jsonValid && next.body === null) discoveryReady.value = true;
    else if (
        next.status === 200 &&
        next.jsonValid &&
        next.body?.status === 'uploading' &&
        verifyImportStatus(next.body, next.body.uid) &&
        verifyDocxStage(next.body) &&
        /^[a-f0-9]{64}$/.test(next.body.fingerprint || '')
    ) {
        writePointer({
            owner: operationActor,
            uid: next.body.uid,
            fingerprint: next.body.fingerprint
        });
        status.value = next.body;
        discoveryReady.value = true;
        phase.value =
            'Найден другой незавершённый импорт. Выберите именно его данные или отмените его.';
    } else error.value = 'Отмена подтверждена, но список импортов недоступен. Повторите проверку.';
}
async function cancel(keepFields) {
    const uid = attempt.value?.payload.uid || resumeRecord.value?.uid;
    if (
        !uid ||
        !window.confirm(
            keepFields
                ? 'Безопасно отменить прежнюю попытку и сохранить введённые данные для исправления? Если черновик уже создан, будет предложено открыть его.'
                : 'Отменить незавершённый импорт и удалить его временные файлы? Если черновик уже создан, он сохранится.'
        )
    )
        return;
    await run(token => terminateImport(token, uid, keepFields));
}
function discard() {
    return cancel(false);
}
function correct() {
    return cancel(true);
}
function finishCompleted() {
    const uid = completedUid.value;
    if (!uid) return;
    clearForm();
    working.value = false;
    emit('complete', uid);
    emit('close');
}
async function openCompleted() {
    if (!completedUid.value) return;
    await run(async token => {
        if (!(await confirmActor(token)) || !current(token)) return;
        finishCompleted();
    });
}
defineExpose({ dirty, working });
</script>
<style scoped>
.article-import {
    width: min(94vw, 760px);
    max-width: 760px;
    max-height: min(92dvh, 880px);
    border: 1px solid var(--color-border);
    border-radius: 12px;
    padding: 0;
    background: var(--color-surface);
    color: var(--color-text);
    overflow: hidden;
}
.article-import::backdrop {
    background: rgba(15, 35, 27, 0.56);
}
.article-import__form {
    display: flex;
    flex-direction: column;
    max-height: min(92dvh, 880px);
    min-width: 0;
}
.article-import__header,
.article-import__footer {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 12px 16px;
    flex-wrap: wrap;
    border-bottom: 1px solid var(--color-border);
}
.article-import__close {
    min-width: 44px;
    min-height: 44px;
    padding: 4px;
    font-size: 24px;
    line-height: 1;
}
.article-import__header h2 {
    font: 750 22px/1.3 var(--font-body);
    margin: 0;
}
.article-import__header p {
    margin: 4px 0 0;
    font-size: 13px;
}
.article-import__footer {
    justify-content: flex-end;
    border: 0;
    border-top: 1px solid var(--color-border);
}
.article-import__body {
    overflow-y: auto;
    overscroll-behavior: contain;
    padding: 14px 16px;
    min-height: 0;
    display: grid;
    gap: 12px;
}
.article-import__grid {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    gap: 10px;
}
.article-import__wide {
    grid-column: 1/-1;
}
.article-import__field {
    display: grid;
    gap: 5px;
    font-size: 13px;
    font-weight: 650;
    min-width: 0;
}
.article-import__field input,
.article-import__field select,
.article-import__field textarea {
    border: 1px solid var(--color-border);
    border-radius: 6px;
    min-width: 0;
    width: 100%;
    padding: 8px;
    font: 400 14px/1.5 var(--font-body);
    min-height: 44px;
    background: var(--color-surface);
    color: inherit;
}
.article-import__field textarea {
    resize: vertical;
    font-family: monospace;
}
.article-import__fieldset {
    min-width: 0;
    border: 1px solid var(--color-border);
    border-radius: 8px;
    margin: 0;
    padding: 10px;
}
.article-import__fieldset legend {
    padding: 0 5px;
    font-weight: 750;
    font-size: 15px;
}
.article-import__source-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;
    margin-bottom: 8px;
}
.article-import__radio {
    display: flex;
    align-items: center;
    gap: 6px;
    min-height: 44px;
    font-size: 13px;
}
.article-import__file {
    width: 100%;
    display: grid;
    gap: 4px;
    font-size: 13px;
    font-weight: 650;
    min-width: 0;
}
.article-import__source-actions .article-import__file {
    flex: 1 1 220px;
}
.article-import__file input {
    max-width: 100%;
    width: 100%;
    font-size: 13px;
    min-height: 44px;
}
.article-import__file input::file-selector-button {
    font: inherit;
    min-height: 36px;
    border: 1px solid var(--color-border);
    border-radius: 6px;
    background: var(--color-surface);
    color: var(--color-accent-dark);
    padding: 6px 9px;
    cursor: pointer;
}
.article-import__hint,
.article-import__notice {
    font-size: 12px;
    color: var(--color-text-muted);
    margin: 5px 0;
    overflow-wrap: anywhere;
}
.article-import__files,
.article-import__matches {
    list-style: none;
    padding: 0;
    margin: 6px 0;
    max-height: 132px;
    overflow-y: auto;
    font-size: 13px;
}
.article-import__files li,
.article-import__matches li {
    overflow-wrap: anywhere;
    min-width: 0;
}
.article-import__matches li {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 8px;
    border-bottom: 1px solid var(--color-border);
    padding: 4px 0;
}
.article-import__matches li strong {
    flex: none;
}
.article-import__preview,
.article-import__progress {
    border: 1px solid var(--color-border);
    padding: 10px;
    border-radius: 8px;
    min-width: 0;
}
.article-import__preview h3 {
    font: 750 16px/1.3 var(--font-body);
    margin: 0 0 6px;
}
.article-import__preview p,
.article-import__progress p {
    margin: 3px 0;
    font-size: 13px;
    overflow-wrap: anywhere;
}
.article-import__excerpt {
    white-space: pre-wrap;
    max-height: 90px;
    overflow-y: auto;
    color: var(--color-text-muted);
}
.article-import__progress progress {
    width: 100%;
}
.article-import__errors {
    color: #983b2d;
    font-size: 13px;
    overflow-wrap: anywhere;
    margin: 6px 0;
}
@media (max-width: 600px) {
    .article-import__grid {
        grid-template-columns: minmax(0, 1fr);
    }
    .article-import__header,
    .article-import__footer,
    .article-import__body {
        padding-inline: 10px;
    }
    .article-import__header {
        display: grid;
        grid-template-columns: minmax(0, 1fr) 44px;
        align-items: start;
    }
    .article-import__header h2 {
        font-size: 18px;
    }
    .article-import__field textarea {
        max-height: 140px;
        min-height: 84px;
    }
    .article-import__footer .button {
        flex: 1 1 130px;
        min-height: 44px;
        white-space: normal;
    }
}
</style>
