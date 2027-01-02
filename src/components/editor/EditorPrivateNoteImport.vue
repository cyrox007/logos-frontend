<template>
    <details class="note-import" :open="expanded" @toggle="toggle">
        <summary>Импорт исходной заметки (TXT / HTML / Markdown)</summary>
        <p v-if="!visible" role="status">Проверяем редакторскую сессию…</p>
        <template v-else>
            <p>
                Локальный исходник сохраняется в личной мастерской. Ничего не публикуется. DOCX, ZIP
                и иллюстрации напрямую сюда пока не загружаются. DOCX без иллюстраций доступен в
                подготовленном пакете.
            </p>
            <p v-if="error" role="alert">{{ error }}</p>
            <p v-if="notice" role="status">{{ notice }}</p>
            <section v-if="canImport" aria-label="Подготовленный исследовательский пакет">
                <button
                    v-if="!packageMode && !dirty && !receipt"
                    type="button"
                    class="button button--outline"
                    :disabled="busy"
                    @click="packageMode = true"
                >
                    Выбрать подготовленный пакет
                </button>
                <template v-if="packageMode">
                    <label v-if="!packageData"
                        >Локальная папка подготовленного пакета<input
                            type="file"
                            webkitdirectory
                            multiple
                            :disabled="busy"
                            @change="choosePackage"
                    /></label>
                    <p v-if="!packageData">
                        Выберите папку, созданную проверкой M13.4. ZIP не распаковывается в браузере
                        или на сервере. На устройствах без выбора папки используйте обычный импорт
                        одного исходника.
                    </p>
                    <template v-if="packageData">
                        <p>
                            Проверено единиц пакета: {{ packageData.units.length }}. Выберите одну
                            заметку для отдельного подтверждения. Другие материалы не загружаются.
                        </p>
                        <label
                            >Единица пакета<select
                                v-model="selectedPackageKey"
                                :disabled="busy || dirty || !!receipt"
                            >
                                <option value="">Не выбрана</option>
                                <option
                                    v-for="unit in packageData.units"
                                    :key="unit.key"
                                    :value="unit.key"
                                    :disabled="!unit.supported"
                                >
                                    {{ unit.title || unit.key }} · {{ unit.format
                                    }}{{ unit.supported ? '' : ' — отдельный этап импорта' }}
                                </option>
                            </select></label
                        >
                        <button
                            v-if="!packageUnit && !receipt"
                            type="button"
                            class="button button--outline"
                            :disabled="busy || dirty || !selectedPackageKey"
                            @click="selectPackageUnit"
                        >
                            Подготовить выбранную заметку
                        </button>
                    </template>
                    <button
                        v-if="!dirty && !receipt"
                        type="button"
                        class="button button--outline"
                        :disabled="busy"
                        @click="reset"
                    >
                        Закрыть пакет
                    </button>
                </template>
            </section>
            <fieldset v-if="canImport" :disabled="busy || !!pending || !!receipt">
                <legend>1. Исходный файл и его постоянная идентичность</legend>
                <label v-if="!packageMode"
                    >Файл UTF-8 (до 128 КиБ)<input
                        type="file"
                        accept=".txt,.html,.htm,.md,.markdown,text/plain,text/html,text/markdown"
                        @change="choose"
                /></label>
                <p v-if="fileName">
                    {{ fileName }} · {{ originalSize }} байт · SHA-256 <code>{{ sourceSha }}</code>
                </p>
                <label
                    >Происхождение<select
                        v-model="provider"
                        :disabled="!!packageUnit"
                        aria-label="Происхождение импорта"
                    >
                        <option value="local">Локальный файл</option>
                        <option value="google_docs_export">Локальный экспорт Google Docs</option>
                    </select></label
                >
                <label
                    >Постоянный ключ документа<input
                        v-model="documentKey"
                        :disabled="!!packageUnit"
                        maxlength="160"
                        placeholder="например, research-notes-01"
                /></label>
                <label
                    >Ключ вкладки / части<input
                        v-model="tabKey"
                        :disabled="!!packageUnit"
                        maxlength="160"
                /></label>
                <label
                    >Роль исходника<input
                        v-model="logicalRole"
                        :disabled="!!packageUnit"
                        maxlength="80"
                /></label>
                <label
                    >Редакция источника<input
                        v-model="sourceRevision"
                        :disabled="!!packageUnit"
                        maxlength="160"
                /></label>
                <label
                    >Название заметки (необязательно)<input
                        v-model="title"
                        :disabled="!!packageUnit"
                        maxlength="255"
                /></label>
                <label
                    >Происхождение текста<select
                        v-model="provenanceKind"
                        aria-label="Происхождение текста"
                    >
                        <option value="unknown">Не определено</option>
                        <option value="author">Автор</option>
                        <option value="dictation">Диктовка</option>
                        <option value="quotation">Цитата</option>
                        <option value="paraphrase">Пересказ</option>
                        <option value="editor_suggestion">Редакторское предложение</option>
                        <option value="ai_suggestion">Предложение ИИ</option>
                    </select></label
                >
                <label
                    >Пометка об источнике<input v-model="provenanceDetail" maxlength="8000"
                /></label>
            </fieldset>
            <div v-if="canImport" class="note-import__actions">
                <button
                    v-if="!pending && !receipt"
                    type="button"
                    class="button button--primary"
                    :disabled="busy || !validInput"
                    @click="preview"
                >
                    Проверить без сохранения
                </button>
                <button
                    v-if="!pending && !receipt && dirty"
                    type="button"
                    class="button button--outline"
                    :disabled="busy"
                    @click="reset"
                >
                    Отменить подготовку
                </button>
            </div>
            <section v-if="plan && !receipt" aria-label="Предпросмотр импорта">
                <h4>2. Предпросмотр без сохранения</h4>
                <p v-if="plan.state === 'new'">Будет создана одна новая личная заметка.</p>
                <p v-else-if="plan.state === 'update'">
                    Будет добавлена новая редакция существующей заметки. Исходная редакция
                    {{ plan.applied_version }} сохранится.
                </p>
                <p v-else-if="plan.state === 'target_conflict'" role="alert">
                    Текущая заметка изменена вручную, архивирована или имеет другой формат. Импорт
                    ничего не заменит. Прежняя импортированная версия {{ plan.applied_version }},
                    текущая {{ plan.current_version }}.
                </p>
                <p v-else-if="plan.state === 'revision_conflict'" role="alert">
                    Этот ключ редакции уже связан с другим содержимым. Проверьте идентичность
                    оригинала; ничего не сохранено.
                </p>
                <p v-else>Эта точная редакция уже импортирована. Новых записей не будет.</p>
                <section
                    v-if="plan.conversion"
                    :aria-label="
                        format === 'docx' ? 'Преобразование DOCX' : 'Преобразование Markdown'
                    "
                >
                    <p>
                        Преобразование: заголовки — {{ plan.conversion.counts.headings || 0 }};
                        таблицы — {{ plan.conversion.counts.tables || 0 }}; сноски —
                        {{ plan.conversion.counts.footnotes || 0 }}; ссылки на сноски —
                        {{ plan.conversion.counts.footnote_refs || 0 }}; другие ссылки —
                        {{ plan.conversion.counts.links || 0 }}.
                    </p>
                    <p v-if="plan.conversion.heading_shift">
                        Уровни заголовков сдвинуты на один: h1 → h2. Относительная иерархия
                        сохранена.
                    </p>
                    <p>Каноническая структура заметки (инертный HTML):</p>
                    <pre class="note-import__preview">{{ plan.conversion.html }}</pre>
                </section>
                <p v-if="format === 'docx'">
                    Бинарный DOCX сохранится без изменений только после подтверждения.
                </p>
                <template v-else
                    ><p>Исходник (текст без выполнения HTML):</p>
                    <pre class="note-import__preview">{{ raw }}</pre>
                </template>
                <button
                    v-if="plan.state === 'new' || plan.state === 'update'"
                    type="button"
                    class="button button--primary"
                    :disabled="busy || !!pending"
                    @click="commit"
                >
                    Подтвердить импорт заметки
                </button>
                <button
                    v-if="plan.state === 'already_imported'"
                    type="button"
                    class="button button--outline"
                    :disabled="busy"
                    @click="useExisting"
                >
                    Открыть найденную квитанцию
                </button>
                <button
                    v-if="pending"
                    type="button"
                    class="button button--primary"
                    :disabled="busy"
                    @click="submit"
                >
                    Проверить и повторить точный импорт
                </button>
                <button
                    v-if="pending"
                    type="button"
                    class="button button--outline"
                    :disabled="busy"
                    @click="leaveUnknown"
                >
                    Выйти с неподтверждённым результатом
                </button>
            </section>
            <section v-if="receipt" aria-label="Квитанция импорта">
                <h4>Квитанция сохранена</h4>
                <p>
                    Импортированная редакция {{ receipt.target_version }} · текущая редакция
                    {{ receipt.current_version }}. Исходные байты сохранены, без публикации.
                </p>
                <button
                    type="button"
                    class="button button--primary"
                    :disabled="busy"
                    @click="openNote(receipt)"
                >
                    Открыть заметку
                </button>
                <button
                    type="button"
                    class="button button--outline"
                    :disabled="busy"
                    @click="download(receipt)"
                >
                    {{
                        receipt.source_format === 'docx'
                            ? 'Скачать исходный DOCX'
                            : 'Скачать исходный UTF-8'
                    }}
                </button>
                <button
                    type="button"
                    class="button button--outline"
                    :disabled="busy"
                    @click="nextImport"
                >
                    Следующий импорт
                </button>
            </section>
            <button
                type="button"
                class="button button--outline"
                :disabled="busy || !!pending"
                @click="loadHistory(false)"
            >
                История импорта
            </button>
            <ul v-if="history.length" aria-label="История импорта заметок">
                <li v-for="item in history" :key="item.receipt_id">
                    <strong
                        >{{ item.document_key }} · {{ item.tab_key }} ·
                        {{ item.logical_role }}</strong
                    >
                    <span
                        >Редакция {{ item.source_revision }} · заметка v{{ item.target_version }} ·
                        текущая v{{ item.current_version }}</span
                    >
                    <button
                        type="button"
                        class="button button--outline"
                        :disabled="busy || dirty"
                        @click="openNote(item)"
                    >
                        Открыть заметку
                    </button>
                    <button
                        type="button"
                        class="button button--outline"
                        :disabled="busy"
                        @click="download(item)"
                    >
                        {{
                            item.source_format === 'docx'
                                ? 'Скачать исходный DOCX'
                                : 'Скачать исходный UTF-8'
                        }}
                    </button>
                </li>
            </ul>
            <button
                v-if="historyBefore"
                type="button"
                class="button button--outline"
                :disabled="busy || !!pending"
                @click="loadHistory(true)"
            >
                Ещё квитанции
            </button>
        </template>
    </details>
</template>
<script setup>
import { computed, ref, shallowRef, watch, onMounted, onBeforeUnmount } from 'vue';
import { openNoteKit, loadNoteKitUnit } from '@/domain/private-note-package.mjs';
import { canonicalUUID, snapshotVersion } from '@/domain/editor-private-snapshot.mjs';
import {
    boundedDocxBytes,
    DOCX_MIME,
    DOCX_SOURCE_LIMIT,
    importFingerprint
} from '@/domain/editor-article-import.mjs';
import { prepareEditorHtml } from '@/domain/editor-html.mjs';
const props = defineProps({
    actor: { type: String, required: true },
    role: { type: String, required: true },
    permissions: { type: Array, required: true }
});
const emit = defineEmits(['dirty', 'working', 'session-expired', 'open-note']);
const canImport = computed(
    () => props.permissions.includes('create') && props.permissions.includes('write')
);
const expanded = ref(false),
    visible = ref(false),
    busy = ref(false),
    error = ref(''),
    notice = ref('');
const raw = ref(''),
    fileName = ref(''),
    sourceSha = ref(''),
    originalSize = ref(0),
    format = ref('text'),
    provider = ref('local'),
    documentKey = ref(''),
    tabKey = ref('main'),
    logicalRole = ref('notes'),
    sourceRevision = ref(''),
    title = ref(''),
    provenanceKind = ref('unknown'),
    provenanceDetail = ref('');
const packageMode = ref(false),
    packageData = shallowRef(null),
    packageUnit = shallowRef(null),
    selectedPackageKey = ref('');
const plan = ref(null),
    pending = ref(null),
    receipt = ref(null),
    history = ref([]),
    historyBefore = ref(null);
let readingPackage = false,
    alive = true,
    generation = 0,
    controller = null,
    attemptUid = null,
    prepared = null;
const base = '/api/editor/note-imports';
const dirty = computed(
    () =>
        !!pending.value ||
        (!receipt.value &&
            !!(
                packageUnit.value ||
                raw.value ||
                documentKey.value ||
                title.value ||
                provenanceDetail.value
            ))
);
watch(dirty, v => emit('dirty', v), { flush: 'sync' });
watch(busy, v => emit('working', v), { flush: 'sync' });
const key = (value, limit) =>
    typeof value === 'string' &&
    value.length > 0 &&
    value.length <= limit &&
    /^[A-Za-z0-9_.:-]+$/.test(value);
const hash = v => typeof v === 'string' && /^[0-9a-f]{64}$/.test(v);
const validInput = computed(
    () =>
        (format.value === 'docx' ? !!packageUnit.value?.docxFile : !!raw.value.trim()) &&
        hash(sourceSha.value) &&
        originalSize.value > 0 &&
        originalSize.value <= (format.value === 'docx' ? DOCX_SOURCE_LIMIT : 131072) &&
        key(documentKey.value, 160) &&
        key(tabKey.value, 160) &&
        key(logicalRole.value, 80) &&
        key(sourceRevision.value, 160)
);
function invalidate() {
    if (!pending.value && !receipt.value) {
        plan.value = null;
        prepared = null;
        attemptUid = null;
    }
}
watch(
    [
        provider,
        documentKey,
        tabKey,
        logicalRole,
        sourceRevision,
        title,
        provenanceKind,
        provenanceDetail
    ],
    invalidate,
    { flush: 'sync' }
);
watch(
    provider,
    value => {
        if (value === 'google_docs_export' && sourceRevision.value === sourceSha.value)
            sourceRevision.value = '';
        else if (value === 'local' && !sourceRevision.value && sourceSha.value)
            sourceRevision.value = sourceSha.value;
    },
    { flush: 'sync' }
);
function own(token) {
    if (!alive || token !== generation) throw Error();
}
async function verify(token, signal) {
    const response = await fetch('/api/editor/me', {
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        signal
    });
    const me = await response.json().catch(() => null);
    own(token);
    if (
        response.status === 401 ||
        (response.ok &&
            (me?.uid !== props.actor ||
                me.role !== props.role ||
                !Array.isArray(me.permissions) ||
                JSON.stringify([...me.permissions].sort()) !==
                    JSON.stringify([...props.permissions].sort())))
    ) {
        clearPrivate();
        emit('session-expired');
        throw Error();
    }
    if (!response.ok || !me?.permissions.includes('read')) throw Error();
    return me;
}
function clearPrivate() {
    generation++;
    controller?.abort();
    controller = null;
    busy.value = false;
    packageMode.value = false;
    packageData.value = null;
    packageUnit.value = null;
    selectedPackageKey.value = '';
    raw.value = '';
    fileName.value = '';
    sourceSha.value = '';
    originalSize.value = 0;
    provider.value = 'local';
    documentKey.value = '';
    tabKey.value = 'main';
    logicalRole.value = 'notes';
    format.value = 'text';
    sourceRevision.value = '';
    title.value = '';
    provenanceKind.value = 'unknown';
    provenanceDetail.value = '';
    plan.value = null;
    pending.value = null;
    receipt.value = null;
    history.value = [];
    historyBefore.value = null;
    prepared = null;
    attemptUid = null;
}
function reset() {
    if (dirty.value && !window.confirm('Очистить подготовленный локальный импорт?')) return;
    clearPrivate();
    error.value = '';
    notice.value = '';
}
async function nextImport() {
    if (!packageData.value || !receipt.value) {
        reset();
        return;
    }
    const kit = packageData.value;
    void work(async (token, signal) => {
        await verify(token, signal);
        own(token);
        clearPrivate();
        packageMode.value = true;
        packageData.value = kit;
        notice.value = 'Выберите следующую единицу пакета.';
    });
}
function readLocalPackage(read, apply, errorMessage) {
    // The native directory picker can restore window focus before or after
    // change. It must not drop a selected folder or expose pre-check names.
    if (busy.value) {
        if (readingPackage || dirty.value || pending.value || receipt.value) return;
        controller?.abort();
        generation++;
        busy.value = false;
    }
    readingPackage = true;
    conceal();
    void work(async (token, signal) => {
        await verify(token, signal);
        let value,
            invalid = false;
        try {
            value = await read();
        } catch {
            invalid = true;
        }
        await verify(token, signal);
        own(token);
        visible.value = expanded.value && document.visibilityState === 'visible';
        if (invalid) throw { safe: errorMessage };
        apply(value);
    }).finally(() => {
        readingPackage = false;
    });
}
function choosePackage(event) {
    const files = [...event.target.files];
    event.target.value = '';
    if (!files.length || dirty.value || receipt.value) return;
    readLocalPackage(
        () => openNoteKit(files),
        kit => {
            packageData.value = kit;
            selectedPackageKey.value = '';
        },
        'Пакет не прошёл проверку манифеста или файлов. Ничего не загружено.'
    );
}
function selectPackageUnit() {
    if (!packageData.value || dirty.value || receipt.value || !selectedPackageKey.value) return;
    const kit = packageData.value,
        key = selectedPackageKey.value;
    readLocalPackage(
        () => loadNoteKitUnit(kit, key),
        unit => {
            packageUnit.value = unit;
            raw.value = unit.raw;
            fileName.value = unit.name;
            originalSize.value = unit.originalSize;
            sourceSha.value = unit.sourceSha;
            format.value = unit.format;
            provider.value = unit.identity.provider;
            documentKey.value = unit.identity.document_key;
            tabKey.value = unit.identity.tab_key;
            logicalRole.value = unit.identity.logical_role;
            sourceRevision.value = unit.identity.source_revision;
            title.value = unit.title;
            provenanceKind.value = 'unknown';
        },
        'Байты выбранной единицы не совпали с манифестом пакета. Ничего не загружено.'
    );
}
function toggle(e) {
    expanded.value = e.target.open;
    if (!e.target.open && dirty.value) {
        e.target.open = true;
        expanded.value = true;
        return;
    }
    if (e.target.open) focus();
    else conceal();
}
async function work(fn) {
    if (!alive || busy.value) return;
    const token = ++generation;
    controller = new AbortController();
    const { signal } = controller;
    busy.value = true;
    error.value = '';
    notice.value = '';
    try {
        await fn(token, signal);
    } catch (e) {
        if (alive && token === generation)
            error.value =
                e?.safe || 'Не удалось подтвердить операцию. Ваш исходник сохранён в форме.';
    } finally {
        if (alive && token === generation) busy.value = false;
    }
}
async function call(path, token, signal, body) {
    const docx = body?.format === 'docx';
    let encoded = body ? JSON.stringify(body) : undefined;
    if (docx) {
        const file = packageUnit.value?.docxFile;
        if (!file || file.size !== body.original_size || !['/preview', '/commit'].includes(path))
            throw Error();
        const meta = new TextEncoder().encode(encoded);
        if (meta.byteLength > 49152) throw Error();
        const size = new ArrayBuffer(4);
        new DataView(size).setUint32(0, meta.byteLength, false);
        encoded = new Blob([size, meta, file]);
        path = '/docx-' + path.slice(1);
    }
    const response = await fetch(base + path, {
        method: body ? 'POST' : 'GET',
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        signal,
        headers: {
            'X-Logos-Research-Actor': props.actor,
            ...(body
                ? {
                      'Content-Type': docx
                          ? 'application/vnd.logos.note-docx+octet-stream'
                          : 'application/json'
                  }
                : {})
        },
        ...(body ? { body: encoded } : {})
    });
    const data = await response.json().catch(() => null);
    own(token);
    if (response.status === 401 || data?.code === 'research_actor_mismatch') {
        clearPrivate();
        emit('session-expired');
        throw Error();
    }
    await verify(token, signal);
    own(token);
    return { status: response.status, data };
}
const hex = bytes =>
    Array.from(new Uint8Array(bytes), b => b.toString(16).padStart(2, '0')).join('');
async function sha(bytes) {
    return hex(await crypto.subtle.digest('SHA-256', bytes));
}
function choose(event) {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file || pending.value || receipt.value) return;
    invalidate();
    void work(async (token, signal) => {
        await verify(token, signal);
        if (file.size < 1 || file.size > 131072 || !/\.(txt|html?|md|markdown)$/i.test(file.name))
            throw { safe: 'Выберите TXT, HTML или Markdown в UTF-8 до 128 КиБ.' };
        const bytes = await file.arrayBuffer();
        const source = new TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(bytes);
        const checksum = await sha(bytes);
        if (!source.trim() || (await sha(new TextEncoder().encode(source))) !== checksum)
            throw { safe: 'Не удаётся сохранить исходные UTF-8 байты без изменений.' };
        await verify(token, signal);
        own(token);
        raw.value = source;
        fileName.value = file.name;
        sourceSha.value = checksum;
        originalSize.value = bytes.byteLength;
        format.value = /\.html?$/i.test(file.name)
            ? 'html'
            : /\.(md|markdown)$/i.test(file.name)
            ? 'markdown'
            : 'text';
        sourceRevision.value = provider.value === 'local' ? checksum : '';
    });
}
function payload() {
    return {
        uid: attemptUid || (attemptUid = crypto.randomUUID()),
        provider: provider.value,
        document_key: documentKey.value,
        tab_key: tabKey.value,
        logical_role: logicalRole.value,
        source_revision: sourceRevision.value,
        source_sha256: sourceSha.value,
        format: format.value,
        ...(format.value === 'docx'
            ? {
                  original_size: originalSize.value,
                  canonical_sha256: packageUnit.value.canonicalSha,
                  conversion_sha256: packageUnit.value.conversionSha
              }
            : { original: raw.value }),
        title: title.value,
        provenance_kind: provenanceKind.value,
        provenance_detail: provenanceDetail.value
    };
}
const conversionKeys = [
    'headings',
    'tables',
    'table_cells',
    'footnotes',
    'footnote_refs',
    'links',
    'code_blocks',
    'paragraphs',
    'lists',
    'quotes'
];
function validConversion(value, withHtml = false) {
    if (value?.parser === 'logos-offline-docx/1') {
        const keys = [
            'headings',
            'paragraphs',
            'tables',
            'table_cells',
            'footnotes',
            'footnote_refs',
            'native_note_markers',
            'links',
            'lists',
            'tabs',
            'bookmarks'
        ];
        return (
            value.policy_version === 3 &&
            hash(value.sha256) &&
            hash(value.conversion_sha256) &&
            [0, 1].includes(value.heading_shift) &&
            value.counts &&
            typeof value.counts === 'object' &&
            !Array.isArray(value.counts) &&
            Object.entries(value.counts).every(
                ([key, count]) =>
                    keys.includes(key) && Number.isSafeInteger(count) && count >= 0 && count <= 8000
            ) &&
            (!withHtml ||
                (typeof value.html === 'string' &&
                    new TextEncoder().encode(value.html).byteLength <= 131072))
        );
    }
    return (
        value &&
        value.parser === 'markdown-it-py/4.4.0+mdit-py-plugins/0.8.0' &&
        value.policy_version === 2 &&
        hash(value.sha256) &&
        [0, 1].includes(value.heading_shift) &&
        value.counts &&
        Object.keys(value.counts).length === conversionKeys.length &&
        conversionKeys.every(
            key =>
                Number.isInteger(value.counts[key]) &&
                value.counts[key] >= 0 &&
                value.counts[key] <= 8000
        ) &&
        (!withHtml ||
            (typeof value.html === 'string' &&
                new TextEncoder().encode(value.html).byteLength <= 131072))
    );
}
async function verifyConversion(value, token, signal) {
    if (!['markdown', 'docx'].includes(value.format)) return;
    if (
        !validConversion(value.conversion, true) ||
        (await sha(new TextEncoder().encode(value.conversion.html))) !== value.conversion.sha256 ||
        prepareEditorHtml(value.conversion.html, { allowImages: false }).changed
    )
        throw Error();
    if (
        value.format === 'docx' &&
        (!packageUnit.value ||
            value.conversion.sha256 !== packageUnit.value.canonicalSha ||
            value.conversion.conversion_sha256 !== packageUnit.value.conversionSha ||
            (await importFingerprint(value.conversion.counts)) !==
                (await importFingerprint(packageUnit.value.native.counts)) ||
            value.conversion.heading_shift !== packageUnit.value.native.heading_shift)
    )
        throw Error();
    await verify(token, signal);
    own(token);
}
const diagnostics = {
    size: 'Размер или длина строк превышают допустимый предел.',
    depth: 'Слишком глубокая вложенность.',
    parse: 'Не удалось разобрать структуру.',
    duplicate_reference: 'Повторное определение ссылки.',
    unused_reference: 'Есть неиспользуемое определение ссылки.',
    unused_footnote: 'Есть сноска без ссылки на неё.',
    duplicate_or_unsupported_footnote: 'Повторное или неподдерживаемое определение сноски.',
    heading_depth: 'Иерархия заголовков не помещается в поддерживаемые уровни.',
    heading_anchor: 'Некорректный или повторный идентификатор заголовка.',
    footnote_limit: 'Слишком много сносок или ссылок.',
    footnote_location: 'Сноска в неподдерживаемом месте.',
    table_shape: 'В строке таблицы отсутствует или имеется лишняя ячейка.',
    table_limit: 'Слишком большая таблица.',
    link_attributes: 'Неподдерживаемые атрибуты ссылки или слишком много ссылок.',
    unresolved_reference: 'Не удалось разрешить ссылку или сноску.',
    unsafe_link: 'Ссылка не соответствует безопасному формату Logos.',
    image: 'Иллюстрации будут поддерживаться отдельным этапом.',
    raw_html: 'В Markdown обнаружен сырой HTML. Выберите канонический HTML отдельно.',
    unsupported_inline: 'Неподдерживаемая строчная конструкция.',
    unsupported_block: 'Неподдерживаемый блок.',
    unsupported_attributes: 'Атрибуты списка или таблицы нельзя сохранить без изменений.',
    fence_language: 'Разметка языка блока кода пока не поддерживается.',
    converted_size: 'Преобразованная заметка слишком велика.',
    canonical: 'Результат не соответствует безопасному HTML заметки.',
    structure: 'Структура не сохранена без потерь.'
};
function previewError(result) {
    const value = result.data;
    if (
        result.status === 422 &&
        value?.code === 'markdown_unsupported' &&
        Object.prototype.hasOwnProperty.call(diagnostics, value.reason)
    )
        return `${diagnostics[value.reason]}${
            Number.isInteger(value.line) && value.line >= 1 && value.line <= 4096
                ? ' Строка ' + value.line + '.'
                : ''
        } Ничего не сохранено.`;
    if (result.status === 422 && value?.code === 'import_docx_unsupported')
        return 'DOCX содержит неподдерживаемую структуру или иллюстрации; ничего не сохранено.';
    return result.status === 422
        ? 'Формат, исходник или ключи не прошли проверку. Никаких записей не создано.'
        : 'Предпросмотр не подтверждён.';
}
const attemptSize = attempt =>
    attempt.format === 'docx'
        ? attempt.original_size
        : new TextEncoder().encode(attempt.original).byteLength;
function matchesDocx(value, attempt) {
    return (
        value.policy_version === 3 &&
        value.conversion?.parser === 'logos-offline-docx/1' &&
        validConversion(value.conversion) &&
        (!attempt ||
            (value.conversion.sha256 === attempt.canonical_sha256 &&
                value.conversion.conversion_sha256 === attempt.conversion_sha256))
    );
}
function validReceipt(value, attempt = null, expectedNote = null) {
    return (
        value &&
        canonicalUUID(value.receipt_id) &&
        canonicalUUID(value.note_id) &&
        key(value.source_revision, 160) &&
        hash(value.source_sha256) &&
        ['text', 'html', 'markdown', 'docx'].includes(value.source_format) &&
        Number.isInteger(value.original_size) &&
        value.original_size > 0 &&
        value.original_size <= (value.source_format === 'docx' ? DOCX_SOURCE_LIMIT : 131072) &&
        snapshotVersion(value.target_version) &&
        snapshotVersion(value.current_version) &&
        value.current_version >= value.target_version &&
        ['active', 'archived', 'trashed'].includes(value.current_status) &&
        (value.source_format === 'markdown'
            ? value.policy_version === 2 &&
              value.conversion?.policy_version === 2 &&
              validConversion(value.conversion)
            : value.source_format === 'docx'
            ? matchesDocx(value, attempt)
            : value.policy_version === 1) &&
        (!attempt ||
            (value.source_revision === attempt.source_revision &&
                value.source_sha256 === attempt.source_sha256 &&
                value.source_format === attempt.format &&
                value.original_size === attemptSize(attempt))) &&
        (!expectedNote || value.note_id === expectedNote)
    );
}
function validPlan(value, attempt) {
    return (
        value &&
        ['new', 'update', 'already_imported', 'target_conflict', 'revision_conflict'].includes(
            value.state
        ) &&
        hash(value.preview_token) &&
        value.source_sha256 === attempt.source_sha256 &&
        value.original_size === attemptSize(attempt) &&
        value.format === attempt.format &&
        (attempt.format === 'markdown'
            ? value.policy_version === 2 &&
              value.conversion?.policy_version === 2 &&
              validConversion(value.conversion, true)
            : attempt.format === 'docx'
            ? matchesDocx(value, attempt) && validConversion(value.conversion, true)
            : value.policy_version === 1) &&
        (value.state === 'new'
            ? value.note_id === null &&
              value.applied_version === null &&
              value.current_version === null &&
              value.current_status === null
            : canonicalUUID(value.note_id) &&
              snapshotVersion(value.applied_version) &&
              snapshotVersion(value.current_version) &&
              value.current_version >= value.applied_version &&
              ['active', 'archived', 'trashed'].includes(value.current_status)) &&
        (value.state !== 'update' ||
            (value.current_status === 'active' &&
                value.current_version === value.applied_version)) &&
        (value.state === 'already_imported'
            ? validReceipt(value.receipt, attempt, value.note_id) &&
              value.receipt.current_version === value.current_version &&
              value.receipt.current_status === value.current_status
            : value.receipt === null)
    );
}
function preview() {
    if (!canImport.value || !validInput.value || pending.value || receipt.value) return;
    void work(async (token, signal) => {
        plan.value = null;
        prepared = null;
        await verify(token, signal);
        const attempt = payload();
        const result = await call('/preview', token, signal, attempt);
        if (result.status !== 200 || !validPlan(result.data, attempt))
            throw { safe: previewError(result) };
        await verifyConversion(result.data, token, signal);
        if (
            packageUnit.value &&
            attempt.format === 'markdown' &&
            result.data.conversion.sha256 !== packageUnit.value.canonicalSha
        )
            throw {
                safe: 'Преобразованный текст не совпал с проверенным пакетом. Ничего не сохранено.'
            };
        prepared = attempt;
        plan.value = result.data;
    });
}
function useExisting() {
    if (!plan.value || plan.value.state !== 'already_imported' || !prepared) return;
    void work(async (token, signal) => {
        await verify(token, signal);
        const result = await call('/' + plan.value.receipt.receipt_id, token, signal);
        if (
            result.status !== 200 ||
            !validReceipt(result.data, prepared, plan.value.note_id) ||
            result.data.receipt_id !== plan.value.receipt.receipt_id ||
            result.data.target_version !== plan.value.receipt.target_version
        )
            throw Error();
        if (
            ['markdown', 'docx'].includes(prepared.format) &&
            result.data.conversion.sha256 !== plan.value.conversion.sha256
        )
            throw Error();
        receipt.value = result.data;
    });
}
function commit() {
    if (
        !prepared ||
        !plan.value ||
        !['new', 'update'].includes(plan.value.state) ||
        pending.value ||
        receipt.value
    )
        return;
    pending.value = {
        body: { ...prepared, preview_token: plan.value.preview_token },
        target: plan.value.note_id || prepared.uid,
        status: plan.value.state,
        baseVersion: plan.value.current_version,
        convertedSha: plan.value.conversion?.sha256 || null
    };
    void submit();
}
function submit() {
    if (!pending.value) return;
    return work(async (token, signal) => {
        const attempt = pending.value;
        await verify(token, signal);
        const result = await call('/commit', token, signal, attempt.body);
        if (result.status === 409 || result.status === 422) {
            pending.value = null;
            plan.value = null;
            prepared = null;
            throw {
                safe: 'Сохранение отклонено: проверьте состояние, идентичность и лимиты. Исходник остался в форме.'
            };
        }
        if (
            ![200, 201].includes(result.status) ||
            !validReceipt(result.data, attempt.body) ||
            (['markdown', 'docx'].includes(attempt.body.format) &&
                result.data.conversion.sha256 !== attempt.convertedSha)
        )
            throw Error();
        if (result.data.note_id !== attempt.target) {
            if (result.status !== 200 || attempt.status !== 'new') throw Error();
            const request = { ...attempt.body };
            delete request.preview_token;
            const check = await call('/preview', token, signal, request);
            if (
                check.status !== 200 ||
                !validPlan(check.data, request) ||
                check.data.state !== 'already_imported' ||
                check.data.receipt.receipt_id !== result.data.receipt_id ||
                check.data.note_id !== result.data.note_id ||
                check.data.receipt.target_version !== result.data.target_version
            )
                throw Error();
            await verifyConversion(check.data, token, signal);
        }
        if (attempt.status === 'new' && result.data.target_version !== 1) throw Error();
        if (
            attempt.status === 'update' &&
            ![attempt.baseVersion, attempt.baseVersion + 1].includes(result.data.target_version)
        )
            throw Error();
        if (
            result.status === 201 &&
            (result.data.receipt_id !== attempt.body.uid ||
                result.data.current_version !== result.data.target_version)
        )
            throw Error();
        receipt.value = result.data;
        pending.value = null;
        notice.value = 'Импорт подтверждён; публикации нет.';
    });
}
function leaveUnknown() {
    if (
        window.confirm(
            'Результат не подтверждён. Сервер мог сохранить заметку. Для проверки выберите тот же документ, вкладку и редакцию; точный повтор не создаст дубль. Выйти?'
        )
    ) {
        clearPrivate();
        notice.value =
            'Для проверки повторите точную идентичность и исходник. Не создавайте другой ключ.';
    }
}
function openNote(item) {
    if (pending.value || (!receipt.value && dirty.value)) return;
    void work(async (token, signal) => {
        await verify(token, signal);
        const result = await call('/' + item.receipt_id, token, signal);
        if (
            result.status !== 200 ||
            !validReceipt(result.data) ||
            result.data.note_id !== item.note_id
        )
            throw Error();
        emit('open-note', item.note_id);
    });
}
function download(item) {
    void work(async (token, signal) => {
        await verify(token, signal);
        if (item.source_format === 'docx') {
            const response = await fetch(base + '/' + item.receipt_id + '/docx-original', {
                credentials: 'same-origin',
                cache: 'no-store',
                redirect: 'error',
                signal,
                headers: { 'X-Logos-Research-Actor': props.actor }
            });
            own(token);
            if (response.status === 401) {
                clearPrivate();
                emit('session-expired');
                throw Error();
            }
            if (
                response.status !== 200 ||
                response.headers.get('X-Logos-Source-Sha256') !== item.source_sha256
            )
                throw Error();
            const blob = await boundedDocxBytes(response, item.original_size);
            if ((await sha(await blob.arrayBuffer())) !== item.source_sha256) throw Error();
            await verify(token, signal);
            own(token);
            const url = URL.createObjectURL(new Blob([blob], { type: DOCX_MIME }));
            const a = document.createElement('a');
            a.href = url;
            a.download = 'original-' + item.receipt_id + '.docx';
            a.click();
            setTimeout(() => URL.revokeObjectURL(url), 1000);
            return;
        }
        const result = await call('/' + item.receipt_id + '/original', token, signal);
        const data = result.data;
        if (
            result.status !== 200 ||
            data?.source_sha256 !== item.source_sha256 ||
            data.source_format !== item.source_format ||
            data.original_size !== item.original_size ||
            typeof data.original !== 'string'
        )
            throw Error();
        const bytes = new TextEncoder().encode(data.original);
        if (bytes.byteLength !== item.original_size || (await sha(bytes)) !== item.source_sha256)
            throw Error();
        await verify(token, signal);
        own(token);
        const url = URL.createObjectURL(new Blob([bytes], { type: 'text/plain;charset=utf-8' }));
        const a = document.createElement('a');
        a.href = url;
        a.download = 'original-' + item.receipt_id + '.txt';
        a.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
    });
}
function loadHistory(more) {
    void work(async (token, signal) => {
        const cursor = more ? historyBefore.value : null;
        if (!more) {
            history.value = [];
            historyBefore.value = null;
        }
        await verify(token, signal);
        const result = await call(
            cursor ? '?before=' + encodeURIComponent(cursor) : '',
            token,
            signal
        );
        const data = result.data;
        if (
            result.status !== 200 ||
            !Array.isArray(data?.items) ||
            data.items.length > 20 ||
            !(data.before === null || canonicalUUID(data.before)) ||
            !data.items.every(
                item =>
                    validReceipt(item) &&
                    ['local', 'google_docs_export'].includes(item.provider) &&
                    key(item.document_key, 160) &&
                    key(item.tab_key, 160) &&
                    key(item.logical_role, 80)
            )
        )
            throw Error();
        history.value = more
            ? [
                  ...history.value,
                  ...data.items.filter(
                      item => !history.value.some(old => old.receipt_id === item.receipt_id)
                  )
              ]
            : data.items;
        historyBefore.value = data.before;
    });
}
function conceal() {
    visible.value = false;
    history.value = [];
    historyBefore.value = null;
}
function focus() {
    if (!expanded.value) return;
    conceal();
    if (readingPackage) return;
    if (busy.value) {
        controller?.abort();
        generation++;
        busy.value = false;
    }
    void work(async (token, signal) => {
        await verify(token, signal);
        own(token);
        visible.value = true;
    });
}
function visibility() {
    if (document.visibilityState !== 'visible') conceal();
    else focus();
}
onMounted(() => {
    window.addEventListener('focus', focus);
    document.addEventListener('visibilitychange', visibility);
});
onBeforeUnmount(() => {
    alive = false;
    generation++;
    controller?.abort();
    emit('dirty', false);
    emit('working', false);
    window.removeEventListener('focus', focus);
    document.removeEventListener('visibilitychange', visibility);
});
</script>
<style scoped>
.note-import {
    border: 1px solid var(--editor-border, #d2d1cb);
    border-radius: 8px;
    padding: 12px;
    margin: 12px 0;
    min-width: 0;
    overflow-wrap: anywhere;
}
.note-import summary {
    cursor: pointer;
    font-weight: 600;
    min-height: 44px;
    padding: 10px 0;
}
.note-import fieldset,
.note-import label {
    display: grid;
    gap: 8px;
    min-width: 0;
}
.note-import fieldset {
    margin: 8px 0;
    border: 1px solid var(--editor-border, #d2d1cb);
}
.note-import input,
.note-import select,
.note-import button {
    min-height: 44px;
    min-width: 0;
    max-width: 100%;
}
.note-import__actions {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
}
.note-import__preview {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    max-height: 300px;
    overflow: auto;
    background: var(--editor-surface, #f4f2ed);
    padding: 10px;
}
.note-import ul {
    list-style: none;
    padding: 0;
    display: grid;
    gap: 10px;
}
.note-import li {
    display: grid;
    gap: 4px;
    border-top: 1px solid var(--editor-border, #d2d1cb);
    padding: 6px;
}
</style>
