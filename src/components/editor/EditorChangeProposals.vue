<template>
    <section class="change-proposals">
        <button
            v-if="!active"
            type="button"
            class="button button--outline"
            :disabled="!available"
            @click="open"
        >
            Предложения редакций
        </button>
        <template v-else>
            <div class="proposal-actions">
                <h3>Предложения редакций</h3>
                <button
                    type="button"
                    class="button button--outline"
                    :disabled="busy || !!pending"
                    @click="close"
                >
                    Вернуться к статье
                </button>
                <button
                    type="button"
                    class="button button--outline"
                    :disabled="busy || !!pending || !!editing"
                    @click="loadList(false)"
                >
                    Обновить список
                </button>
                <button
                    type="button"
                    class="button button--primary"
                    :disabled="busy || !!pending || !!editing"
                    @click="newProposal(draft)"
                >
                    Новое предложение
                </button>
            </div>
            <p>
                Предложение не изменяет статью. Применяется только явно, к той же сохранённой
                редакции, без публикации.
            </p>
            <p v-if="error" role="alert">{{ error }}</p>
            <p v-if="notice" role="status">{{ notice }}</p>
            <ul v-if="!editing">
                <li v-for="row in items" :key="row.id">
                    <button
                        class="button button--outline"
                        type="button"
                        :disabled="busy || !!pending"
                        @click="loadDetail(row.id)"
                    >
                        {{ row.title }} · {{ labels[row.state] }}
                    </button>
                </li>
            </ul>
            <button
                v-if="before && !editing"
                type="button"
                class="button button--outline"
                :disabled="busy || !!pending"
                @click="loadList(true)"
            >
                Ещё предложения
            </button>
            <div v-if="editing" class="proposal-edit">
                <h4>Новая редакция предложения · основа v{{ editing.version }}</h4>
                <p>
                    При согласовании с изменённой статьёй начните с актуального текста; исходное
                    предложение остаётся доступным в сравнении.
                </p>
                <label
                    >Название предложения<input
                        v-model="title"
                        maxlength="255"
                        :readonly="busy || !!pending"
                /></label>
                <VisualArticleEditor
                    :key="editing.version"
                    instance-prefix="proposal-"
                    v-model="content"
                    :readonly="busy || !!pending"
                    :invalid-source="invalid"
                    :block-enabled="false"
                    :media-enabled="false"
                    :note-enabled="false"
                    @source-invalid="invalid = $event"
                />
                <div class="proposal-actions">
                    <button
                        type="button"
                        class="button button--primary"
                        :disabled="busy || !!pending || invalid || !title.trim() || !changed"
                        @click="save"
                    >
                        Сохранить предложение
                    </button>
                    <button
                        type="button"
                        class="button button--outline"
                        :disabled="busy || !!pending"
                        @click="discard"
                    >
                        Отменить ввод
                    </button>
                </div>
            </div>
            <div v-if="detail" class="proposal-comparison">
                <h4>{{ detail.title }} · {{ labels[detail.state] }}</h4>
                <p>
                    Состояние статьи: {{ articleStates[detail.current.status] }} · версия состояния
                    {{ detail.current.state_version }}
                </p>
                <p v-if="detail.state === 'conflict'" role="alert">
                    Статья изменилась после исходной редакции. Старое предложение сохранено;
                    применять его нельзя. Сверьте три редакции, затем создайте новое предложение на
                    актуальной основе.
                </p>
                <p v-if="detail.accepted_version">
                    Принято в редакцию {{ detail.accepted_version }}.
                </p>
                <div class="proposal-columns">
                    <section v-for="col in columns" :key="col.name">
                        <h5>{{ col.name }} · {{ col.title }}</h5>
                        <p>
                            Структурных блоков: {{ col.summary.total }}. Первые 80 блоков, до 1200
                            символов в каждом.
                        </p>
                        <ol>
                            <li v-for="block in col.summary.blocks" :key="block.number">
                                <small
                                    >{{ block.kind }} · {{ block.number
                                    }}<span v-if="block.changed">
                                        · изменённый диапазон</span
                                    ></small
                                >
                                <pre>{{ block.text }}</pre>
                            </li>
                        </ol>
                        <details>
                            <summary>Полный исходник {{ col.name.toLowerCase() }}</summary>
                            <pre>{{ col.content }}</pre>
                        </details>
                    </section>
                </div>
                <div v-if="!editing" class="proposal-actions">
                    <button
                        v-if="detail.state === 'pending' && detail.current.status !== 'archived'"
                        type="button"
                        class="button button--primary"
                        :disabled="busy || !!pending"
                        @click="decide('accept')"
                    >
                        Применить к черновику
                    </button>
                    <button
                        v-if="detail.state === 'conflict' && detail.current.status !== 'archived'"
                        type="button"
                        class="button button--primary"
                        :disabled="busy || !!pending"
                        @click="newProposal(detail.current)"
                    >
                        Создать согласованное предложение
                    </button>
                    <button
                        v-if="['pending', 'conflict'].includes(detail.state)"
                        type="button"
                        class="button button--outline"
                        :disabled="busy || !!pending"
                        @click="decide('reject')"
                    >
                        Отклонить предложение
                    </button>
                </div>
            </div>
            <button
                v-if="pending"
                type="button"
                class="button button--primary"
                :disabled="busy"
                @click="submit"
            >
                Проверить и повторить действие
            </button>
        </template>
    </section>
</template>
<script setup>
import { ref, computed, watch, onBeforeUnmount } from 'vue';
import VisualArticleEditor from '@/components/article/VisualArticleEditor.vue';
import { proposalBlocks, compareProposalBlocks, proposalHash } from '@/domain/editor-proposals.mjs';
const props = defineProps({
    actor: { type: String, required: true },
    role: { type: String, required: true },
    permissions: { type: Array, required: true },
    draft: { type: Object, required: true },
    available: Boolean
});
const emit = defineEmits(['active', 'saved', 'conflict', 'session-expired']);
const articleStates = {
    draft: 'Черновик',
    published: 'На сайте',
    withdrawn: 'Снята с публикации',
    pending: 'Запланирована',
    archived: 'В архиве'
};
const labels = {
    pending: 'Ожидает решения',
    conflict: 'Расхождение версий',
    accepted: 'Принято',
    rejected: 'Отклонено'
};
const active = ref(false),
    items = ref([]),
    before = ref(null),
    detail = ref(null),
    editing = ref(null),
    title = ref(''),
    content = ref(''),
    invalid = ref(false),
    busy = ref(false),
    pending = ref(null),
    error = ref(''),
    notice = ref('');
const changed = computed(
    () =>
        !!editing.value &&
        (title.value.trim() !== editing.value.title || content.value !== editing.value.content)
);
const columns = computed(() =>
    detail.value
        ? [
              ['Основа v' + detail.value.base.version, detail.value.base],
              ['Текущая v' + detail.value.current.version, detail.value.current],
              ['Предложение', detail.value.proposed]
          ].map(([name, value]) => ({
              name,
              title: value.title,
              content: value.content,
              summary:
                  value === detail.value.base
                      ? proposalBlocks(value.content)
                      : compareProposalBlocks(detail.value.base.content, value.content)
          }))
        : []
);
let alive = true,
    generation = 0;
const controller = new AbortController();
const path = () => '/api/editor/drafts/' + props.draft.publication_id + '/proposals';
const uid = v => typeof v === 'string' && /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/.test(v);
const version = v => Number.isSafeInteger(v) && v > 0;
const hash = v => typeof v === 'string' && /^[0-9a-f]{64}$/.test(v);
const textOk = v =>
    v && typeof v.title === 'string' && typeof v.content === 'string' && v.content.length <= 524288;
const summaryOk = x =>
    x &&
    uid(x.id) &&
    x.publication_id === props.draft.publication_id &&
    version(x.base_version) &&
    hash(x.base_hash) &&
    hash(x.proposed_hash) &&
    typeof x.title === 'string' &&
    x.origin === 'manual' &&
    Object.hasOwn(labels, x.state) &&
    (x.accepted_version === null || version(x.accepted_version)) &&
    (x.decision_uid === null || uid(x.decision_uid));
function reset() {
    items.value = [];
    before.value = null;
    detail.value = null;
    editing.value = null;
    title.value = '';
    content.value = '';
    invalid.value = false;
    pending.value = null;
}
function invalidate() {
    generation++;
    reset();
    active.value = false;
    emit('active', false);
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
    if (!alive || generation !== stamp) throw Error();
    const res = await fetch('/api/editor/me', {
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        signal: controller.signal
    });
    const user = await res.json().catch(() => null);
    if (!alive || generation !== stamp) throw Error();
    if (
        res.status === 401 ||
        (res.ok &&
            (user?.uid !== props.actor ||
                user?.role !== props.role ||
                !Array.isArray(user?.permissions) ||
                [...user.permissions].sort().join(',') !== [...props.permissions].sort().join(',')))
    ) {
        invalidate();
        throw Error();
    }
    if (!res.ok || !user.permissions.includes('write')) throw Error();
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
    if (!alive || generation !== stamp) throw Error();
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
async function checked(row, id) {
    const stamp = generation;
    if (
        !summaryOk(row) ||
        row.id !== id ||
        !textOk(row.base) ||
        row.base.version !== row.base_version ||
        !textOk(row.current) ||
        row.current.publication_id !== props.draft.publication_id ||
        !version(row.current.version) ||
        row.current.version < row.base_version ||
        !Number.isSafeInteger(row.current.state_version) ||
        row.current.state_version < 0 ||
        !['draft', 'published', 'withdrawn', 'pending', 'archived'].includes(row.current.status) ||
        (row.current.published_version !== null &&
            (!Number.isSafeInteger(row.current.published_version) ||
                row.current.published_version < 0 ||
                row.current.published_version > row.current.version)) ||
        (row.current.category_id !== null && !uid(row.current.category_id)) ||
        (row.current.metadata !== null &&
            (!row.current.metadata ||
                typeof row.current.metadata !== 'object' ||
                Array.isArray(row.current.metadata))) ||
        (row.current.cover_asset_id !== undefined && !uid(row.current.cover_asset_id)) ||
        !textOk(row.proposed) ||
        row.proposed.title !== row.title
    )
        throw Error();
    if (
        (await proposalHash(row.base.title, row.base.content)) !== row.base_hash ||
        (await proposalHash(row.proposed.title, row.proposed.content)) !== row.proposed_hash
    )
        throw Error();
    if (
        (row.state === 'pending' && row.current.version !== row.base_version) ||
        (row.state === 'conflict' && row.current.version === row.base_version) ||
        (row.state === 'accepted' &&
            (row.accepted_version !== row.base_version + 1 ||
                !row.decision_uid ||
                row.current.version < row.accepted_version)) ||
        (row.state === 'rejected' && (!row.decision_uid || row.accepted_version !== null))
    )
        throw Error();
    await verify(stamp);
    return row;
}
async function work(fn) {
    if (!alive || busy.value) return;
    busy.value = true;
    error.value = '';
    notice.value = '';
    try {
        await fn();
    } catch {
        if (alive && active.value)
            error.value =
                'Не удалось подтвердить действие. Ввод сохранён; повтор использует тот же запрос.';
    } finally {
        if (alive) busy.value = false;
    }
}
function open() {
    if (!props.available || active.value) return;
    active.value = true;
    emit('active', true);
    void loadList(false);
}
function close() {
    if (busy.value || pending.value) return;
    if (changed.value && !window.confirm('Отбросить несохранённый ввод предложения?')) return;
    reset();
    active.value = false;
    emit('active', false);
}
async function readList(more) {
    const result = await call(
        path() + (more && before.value ? '?before=' + encodeURIComponent(before.value) : '')
    );
    if (
        !Array.isArray(result?.items) ||
        result.items.length > 20 ||
        !result.items.every(summaryOk) ||
        (result.before !== null && !uid(result.before))
    )
        throw Error();
    items.value = more
        ? [...items.value, ...result.items.filter(n => !items.value.some(x => x.id === n.id))]
        : result.items;
    before.value = result.before;
}
function loadList(more) {
    return work(() => readList(more));
}
async function readDetail(id) {
    detail.value = await checked(await call(path() + '/' + id), id);
}
function loadDetail(id) {
    return work(() => readDetail(id));
}
function newProposal(base) {
    if (busy.value || pending.value || editing.value || !textOk(base) || !version(base.version))
        return;
    editing.value = base;
    title.value = base.title;
    content.value = base.content;
    invalid.value = false;
}
function discard() {
    if (!changed.value || window.confirm('Отбросить несохранённый ввод предложения?')) {
        editing.value = null;
        title.value = '';
        content.value = '';
        invalid.value = false;
    }
}
function save() {
    if (!editing.value || !changed.value || invalid.value || pending.value || busy.value) return;
    const base = editing.value,
        snapshot = { title: title.value.trim(), content: content.value };
    return work(async () => {
        const baseHash = await proposalHash(base.title, base.content);
        pending.value = {
            kind: 'create',
            body: {
                uid: crypto.randomUUID(),
                base_version: base.version,
                base_hash: baseHash,
                ...snapshot
            }
        };
        await attempt();
    });
}
function decide(action) {
    if (!detail.value || pending.value || busy.value) return;
    const row = detail.value;
    if (action === 'accept' && row.state !== 'pending') return;
    if (
        !window.confirm(
            action === 'accept'
                ? 'Применить эту редакцию к черновику без публикации?'
                : 'Отклонить предложение? История останется.'
        )
    )
        return;
    pending.value = {
        kind: 'decision',
        id: row.id,
        old: row,
        body: {
            uid: crypto.randomUUID(),
            action,
            expected_version: row.current.version,
            expected_state_version: row.current.state_version
        }
    };
    void submit();
}
function submit() {
    return work(attempt);
}
async function attempt() {
    const a = pending.value;
    if (!a) return;
    const id = a.kind === 'create' ? a.body.uid : a.id;
    let row;
    try {
        row = await checked(
            await call(
                a.kind === 'create' ? path() : path() + '/' + id + '/decision',
                'POST',
                a.body
            ),
            id
        );
    } catch (e) {
        if (!alive || pending.value !== a) throw e;
        if (e.status === 409) {
            if (a.kind === 'decision') {
                // A definitive conflict must be reconciled with an authoritative
                // owner-scoped detail before releasing the fixed request.
                await readDetail(id);
                pending.value = null;
                notice.value = 'Статья изменилась. Старое предложение сохранено.';
                return;
            }
            // Exact UUID replay returns its immutable proposal if committed;
            // this confirmed rejection is not an ambiguous ACK.
            pending.value = null;
        }
        if ([403, 404, 422].includes(e.status)) pending.value = null;
        throw e;
    }
    if (a.kind === 'create') {
        if (
            row.base_version !== a.body.base_version ||
            row.base_hash !== a.body.base_hash ||
            row.proposed.title !== a.body.title ||
            row.proposed.content !== a.body.content
        )
            throw Error();
        editing.value = null;
        title.value = '';
        content.value = '';
        invalid.value = false;
        if (row.current.version !== props.draft.version && row.state === 'accepted')
            emit('conflict', row.current.version);
    } else {
        const expected = a.body.action === 'accept' ? 'accepted' : 'rejected';
        if (
            row.state !== expected ||
            row.decision_uid !== a.body.uid ||
            row.base_hash !== a.old.base_hash ||
            row.proposed_hash !== a.old.proposed_hash
        )
            throw Error();
        if (expected === 'accepted') {
            if (
                row.current.version === row.accepted_version &&
                row.current.title === row.proposed.title &&
                row.current.content === row.proposed.content &&
                props.draft.version === a.body.expected_version &&
                row.current.state_version === a.old.current.state_version &&
                row.current.status === a.old.current.status &&
                row.current.published_version === a.old.current.published_version &&
                row.current.category_id === a.old.current.category_id &&
                JSON.stringify(row.current.metadata) === JSON.stringify(a.old.current.metadata) &&
                (row.current.cover_asset_id || null) === (a.old.current.cover_asset_id || null)
            )
                emit('saved', { old: props.draft, draft: row.current });
            else emit('conflict', row.current.version);
        }
    }
    detail.value = row;
    pending.value = null;
    notice.value =
        a.kind === 'create'
            ? 'Предложение сохранено. Состояние: ' + labels[row.state] + '.'
            : row.state === 'accepted'
            ? 'Предложение принято в черновик.'
            : 'Предложение отклонено.';
    await readList(false);
}
onBeforeUnmount(() => {
    alive = false;
    controller.abort();
    emit('active', false);
});
</script>
<style scoped>
.change-proposals {
    margin-block: 8px;
    min-width: 0;
}
.proposal-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
}
.proposal-actions h3 {
    margin: 0 auto 0 0;
}
.proposal-edit label {
    display: grid;
    gap: 4px;
    margin-block: 8px;
}
.proposal-edit input {
    max-width: 100%;
}
.proposal-comparison {
    min-width: 0;
}
.proposal-columns {
    display: grid;
    gap: 8px;
    min-width: 0;
}
.proposal-columns section {
    border: 1px solid var(--editor-border, #d2d1cb);
    padding: 8px;
    min-width: 0;
}
.proposal-columns pre {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    max-height: 14rem;
    overflow: auto;
}
.proposal-columns ol {
    padding-inline-start: 18px;
}
.proposal-columns li small {
    display: block;
    color: var(--editor-muted, #686868);
}
@media (min-width: 1150px) {
    .proposal-columns {
        grid-template-columns: repeat(3, minmax(0, 1fr));
    }
}
</style>
