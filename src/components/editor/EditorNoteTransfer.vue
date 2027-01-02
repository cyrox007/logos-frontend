<template>
    <details class="note-transfer" :open="panelOpen">
        <summary @click.prevent="togglePanel">Перенести фрагмент из заметки</summary>
        <p v-if="panelOpen && checking" role="status">Проверяем доступ…</p>
        <div v-if="panelOpen && !panelVerified && !checking">
            <p v-if="error" role="alert">{{ error }}</p>
            <button type="button" class="button button--outline" @click="verifyOpen">
                Проверить доступ
            </button>
        </div>
        <template v-if="panelOpen && panelVerified">
            <p>
                Только выделенный текст. Источник, ссылки и история заметки остаются приватными.
                Сохраняется новая версия черновика, без публикации.
            </p>
            <p v-if="error" role="alert">{{ error }}</p>
            <p v-if="notice" role="status">{{ notice }}</p>
            <fieldset :disabled="busy || !!pending || !available">
                <label
                    >Собственная заметка
                    <select v-model="selected" aria-label="Заметка для переноса" @change="choose">
                        <option value="">Не выбрана</option>
                        <option v-for="note in notes" :key="note.id" :value="note.id">
                            {{ note.title || 'Без названия' }} · v{{ note.version }}
                        </option>
                    </select>
                </label>
                <button type="button" class="button button--outline" @click="load(false)">
                    Обновить заметки
                </button>
                <button
                    v-if="before"
                    type="button"
                    class="button button--outline"
                    @click="load(true)"
                >
                    Ещё заметки
                </button>
                <label v-if="selected"
                    >Редакция заметки
                    <input
                        v-model.number="version"
                        aria-label="Редакция заметки для переноса"
                        type="number"
                        min="1"
                        :max="maxVersion"
                        @input="clearPreview"
                    />
                </label>
                <button
                    v-if="selected"
                    type="button"
                    class="button button--outline"
                    @click="preview"
                >
                    Показать текст заметки
                </button>
                <template v-if="source">
                    <label
                        >Выделите нужный текст
                        <textarea
                            ref="selection"
                            readonly
                            :value="source.text"
                            rows="5"
                            aria-label="Текст заметки для переноса"
                            @select="capture"
                            @keyup="capture"
                            @mouseup="capture"
                        />
                    </label>
                    <label
                        >Место вставки
                        <select v-model="position" aria-label="Место вставки заметки">
                            <option value="end">В конец черновика</option>
                            <option v-if="paragraphEnd !== null" value="paragraph">
                                После выбранного абзаца
                            </option>
                        </select>
                    </label>
                    <label v-if="fragment"
                        >Будет вставлено ровно это
                        <textarea
                            readonly
                            :value="fragment"
                            rows="3"
                            aria-label="Предпросмотр фрагмента"
                        />
                    </label>
                    <button
                        type="button"
                        class="button button--primary"
                        :disabled="!fragment.trim()"
                        @click="start"
                    >
                        Перенести выделенный текст
                    </button>
                </template>
            </fieldset>
            <p v-if="!available && !pending">Сначала сохраните текущие изменения черновика.</p>
            <button
                v-if="pending"
                type="button"
                class="button button--primary"
                :disabled="busy"
                @click="submit"
            >
                Проверить и повторить перенос
            </button>
        </template>
    </details>
</template>
<script setup>
import { ref, watch, onBeforeUnmount, computed } from 'vue';
const props = defineProps({
    actor: { type: String, required: true },
    role: { type: String, required: true },
    permissions: { type: Array, required: true },
    draft: { type: Object, required: true },
    paragraphEnd: { type: Number, default: null },
    available: Boolean
});
const emit = defineEmits(['locked', 'saved', 'conflict', 'session-expired']);
const notes = ref([]),
    before = ref(null),
    selected = ref(''),
    version = ref(null),
    maxVersion = ref(null),
    source = ref(null),
    selection = ref(null),
    fragment = ref(''),
    startOffset = ref(0),
    endOffset = ref(0),
    position = ref('end'),
    busy = ref(false),
    pending = ref(null),
    error = ref(''),
    notice = ref(''),
    panelOpen = ref(false),
    panelVerified = ref(false),
    checking = ref(false);
const locked = computed(() => !!pending.value || busy.value);
watch(locked, v => emit('locked', v), { flush: 'sync' });
let alive = true,
    loaded = false,
    generation = 0,
    openEpoch = 0;
const controller = new AbortController();
const uid = v => typeof v === 'string' && /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/.test(v);
const digest = async text =>
    Array.from(
        new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text)))
    )
        .map(v => v.toString(16).padStart(2, '0'))
        .join('');
const escape = text =>
    text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/\n/g, '<br>');
const path = () => '/api/editor/drafts/' + props.draft.publication_id + '/note-transfer';
function clearPrivateFields() {
    notes.value = [];
    before.value = null;
    selected.value = '';
    version.value = maxVersion.value = null;
    clearPreview();
    loaded = false;
}
function invalidate() {
    generation++;
    openEpoch++;
    panelOpen.value = false;
    panelVerified.value = false;
    checking.value = false;
    clearPrivateFields();
    pending.value = null;
    emit('session-expired');
}
watch(
    [
        () => props.actor,
        () => props.role,
        () => props.permissions.join(','),
        () => props.draft.publication_id
    ],
    invalidate,
    { flush: 'sync' }
);
async function verify(stamp) {
    if (!alive || stamp !== generation) throw Error();
    const res = await fetch('/api/editor/me', {
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        signal: controller.signal
    });
    const me = await res.json().catch(() => null);
    if (!alive || stamp !== generation) throw Error();
    if (
        res.status === 401 ||
        (res.ok &&
            (me?.uid !== props.actor ||
                me?.role !== props.role ||
                !Array.isArray(me?.permissions) ||
                [...me.permissions].sort().join(',') !== [...props.permissions].sort().join(',')))
    ) {
        invalidate();
        throw Error();
    }
    if (!res.ok || !me.permissions.includes('write')) throw Error();
}
async function call(url, method = 'GET', body) {
    const stamp = generation;
    await verify(stamp);
    const res = await fetch(url, {
        method,
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        signal: controller.signal,
        headers: {
            'X-Logos-Research-Actor': props.actor,
            ...(body ? { 'Content-Type': 'application/json' } : {})
        },
        body: body ? JSON.stringify(body) : undefined
    });
    const data = await res.json().catch(() => null);
    if (!alive || stamp !== generation) throw Error();
    if (res.status === 401 || data?.code === 'research_actor_mismatch') {
        invalidate();
        throw Error();
    }
    await verify(stamp);
    if (!res.ok) {
        const e = Error();
        e.status = res.status;
        e.data = data;
        throw e;
    }
    return data;
}
async function work(fn) {
    if (busy.value || !alive) return;
    busy.value = true;
    error.value = '';
    notice.value = '';
    try {
        await fn();
    } catch {
        if (alive)
            error.value =
                'Не удалось подтвердить перенос или доступ. Выбор сохранён, повтор не создаёт дубликат.';
    } finally {
        if (alive) busy.value = false;
    }
}
function load(more) {
    return work(async () => {
        const result = await call(
            '/api/editor/notes?status=active' +
                (more && before.value ? '&before=' + encodeURIComponent(before.value) : '')
        );
        if (
            !Array.isArray(result?.items) ||
            !result.items.every(
                n =>
                    uid(n.id) &&
                    typeof n.title === 'string' &&
                    Number.isInteger(n.version) &&
                    n.version > 0
            ) ||
            (result.before !== null && typeof result.before !== 'string')
        )
            throw Error();
        notes.value = more
            ? [...notes.value, ...result.items.filter(n => !notes.value.some(x => x.id === n.id))]
            : result.items;
        before.value = result.before;
        loaded = true;
    });
}
function togglePanel() {
    if (panelOpen.value) {
        openEpoch++;
        panelOpen.value = false;
        panelVerified.value = false;
        checking.value = false;
        return;
    }
    panelOpen.value = true;
    panelVerified.value = false;
    void verifyOpen();
}
async function verifyOpen() {
    if (!panelOpen.value) return;
    const token = ++openEpoch,
        stamp = generation;
    panelVerified.value = false;
    checking.value = true;
    error.value = '';
    try {
        await verify(stamp);
        if (!alive || stamp !== generation || token !== openEpoch || !panelOpen.value) return;
        panelVerified.value = true;
        if (!loaded && props.available) await load(false);
    } catch {
        if (alive && stamp === generation && token === openEpoch) {
            clearPrivateFields();
            panelVerified.value = false;
            error.value = 'Не удалось подтвердить доступ. Закрытые заметки не показаны.';
        }
    } finally {
        if (alive && token === openEpoch) checking.value = false;
    }
}
function clearPreview() {
    source.value = null;
    fragment.value = '';
    startOffset.value = endOffset.value = 0;
}
function choose() {
    const row = notes.value.find(n => n.id === selected.value);
    version.value = maxVersion.value = row?.version || null;
    clearPreview();
}
function preview() {
    return work(async () => {
        const id = selected.value,
            v = version.value;
        const row = await call(
            path() + '/source?note_id=' + encodeURIComponent(id) + '&version=' + v
        );
        if (
            row?.note_id !== id ||
            row.version !== v ||
            typeof row.text !== 'string' ||
            row.text.length > 131072 ||
            selected.value !== id ||
            version.value !== v
        )
            throw Error();
        clearPreview();
        source.value = row;
    });
}
function capture() {
    const node = selection.value;
    if (!node || !source.value) return;
    const a = Array.from(source.value.text.slice(0, node.selectionStart)).length,
        b = Array.from(source.value.text.slice(0, node.selectionEnd)).length;
    startOffset.value = a;
    endOffset.value = b;
    fragment.value = Array.from(source.value.text).slice(a, b).join('');
}
async function start() {
    if (!props.available || busy.value || pending.value || !source.value || !fragment.value.trim())
        return;
    if (new TextEncoder().encode(fragment.value).length > 16384) {
        error.value = 'Выделите фрагмент до 16 КиБ.';
        return;
    }
    if (
        !window.confirm('Вставить этот фрагмент и сохранить новую версию черновика без публикации?')
    )
        return;
    const old = props.draft,
        text = fragment.value,
        stamp = generation,
        offset =
            position.value === 'paragraph' && props.paragraphEnd !== null
                ? props.paragraphEnd
                : old.content.length;
    return work(async () => {
        const hash = await digest(text);
        if (!alive || stamp !== generation || props.draft !== old) throw Error();
        pending.value = {
            old,
            body: {
                uid: crypto.randomUUID(),
                expected_version: old.version,
                expected_state_version: old.state_version,
                note_id: source.value.note_id,
                note_version: source.value.version,
                start_offset: startOffset.value,
                end_offset: endOffset.value,
                insert_offset: Array.from(old.content.slice(0, offset)).length,
                fragment_sha256: hash
            },
            content:
                old.content.slice(0, offset) +
                '<p>' +
                escape(text) +
                '</p>' +
                old.content.slice(offset)
        };
        await submitAttempt();
    });
}
function submit() {
    return work(submitAttempt);
}
async function submitAttempt() {
    const attempt = pending.value;
    if (!attempt) return;
    let result;
    try {
        result = await call(path(), 'POST', attempt.body);
    } catch (e) {
        if (!alive || pending.value !== attempt) throw e;
        if (
            e.status === 409 &&
            Number.isInteger(e.data?.current_version) &&
            ((e.data.code === 'draft_version_conflict' &&
                e.data.current_version > attempt.old.version) ||
                (e.data.code === 'draft_state_conflict' &&
                    e.data.current_version === attempt.old.version &&
                    Number.isInteger(e.data.current_state_version) &&
                    e.data.current_state_version >= attempt.old.state_version))
        ) {
            pending.value = null;
            emit('conflict', e.data.current_version);
            notice.value =
                'Черновик или состояние публикации изменились. Выделение сохранено; проверьте актуальную версию.';
            return;
        } else if ([403, 404, 422].includes(e.status)) pending.value = null;
        throw e;
    }
    const b = attempt.body,
        r = result?.receipt,
        d = result?.draft;
    if (
        !r ||
        r.id !== b.uid ||
        r.publication_id !== attempt.old.publication_id ||
        r.base_version !== b.expected_version ||
        r.base_state_version !== b.expected_state_version ||
        r.new_version !== b.expected_version + 1 ||
        r.note_id !== b.note_id ||
        r.note_version !== b.note_version ||
        r.start_offset !== b.start_offset ||
        r.end_offset !== b.end_offset ||
        r.insert_offset !== b.insert_offset ||
        r.fragment_sha256 !== b.fragment_sha256 ||
        !Number.isInteger(result.current_version) ||
        result.current_version < r.new_version ||
        !Number.isInteger(result.current_state_version) ||
        result.current_state_version < r.base_state_version ||
        !['draft', 'published', 'pending', 'withdrawn', 'archived'].includes(result.current_status)
    )
        throw Error();
    if (
        (result.current_version > r.new_version ||
            result.current_state_version !== r.base_state_version) &&
        d === null
    ) {
        pending.value = null;
        emit('conflict', result.current_version);
        notice.value = 'Перенос сохранён в истории; редакция или состояние публикации изменились.';
        return;
    }
    if (
        !d ||
        d.publication_id !== attempt.old.publication_id ||
        d.version !== r.new_version ||
        d.title !== attempt.old.title ||
        d.content !== attempt.content ||
        d.status !== attempt.old.status ||
        d.status !== result.current_status ||
        d.state_version !== result.current_state_version ||
        d.state_version !== attempt.old.state_version ||
        d.published_version !== attempt.old.published_version ||
        d.category_id !== attempt.old.category_id ||
        JSON.stringify(d.metadata) !== JSON.stringify(attempt.old.metadata) ||
        (d.cover_asset_id || null) !== (attempt.old.cover_asset_id || null)
    )
        throw Error();
    emit('saved', { old: attempt.old, draft: d });
    pending.value = null;
    fragment.value = '';
    notice.value = 'Фрагмент сохранён в новой версии черновика.';
}
onBeforeUnmount(() => {
    alive = false;
    controller.abort();
    emit('locked', false);
});
</script>
<style scoped>
.note-transfer {
    margin-top: 12px;
    padding: 8px 12px;
    border: 1px solid var(--editor-border, #d2d1cb);
    border-radius: 5px;
    min-width: 0;
}
.note-transfer label {
    display: grid;
    min-width: 0;
    gap: 4px;
    margin-block: 8px;
}
.note-transfer textarea,
.note-transfer select {
    max-width: 100%;
    min-width: 0;
}
.note-transfer fieldset {
    border: 0;
    padding: 0;
    min-width: 0;
}
.note-transfer .button {
    margin: 4px 4px 4px 0;
}
</style>
