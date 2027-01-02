<template>
    <section class="research-links" aria-labelledby="research-links-title">
        <h3 id="research-links-title">Связанные материалы</h3>
        <p>Связи видны только в мастерской. Не меняют статьи, заметки и публикацию.</p>
        <p v-if="error" role="alert" class="research-links__error">{{ error }}</p>
        <p v-if="notice" role="status">{{ notice }}</p>
        <button
            class="button button--outline"
            type="button"
            :disabled="busy || !!pending"
            @click="load"
        >
            Обновить связи
        </button>
        <p v-if="!current && busy" role="status">Загрузка…</p>
        <p v-else-if="current && !current.items.length">Связей пока нет.</p>
        <ul v-if="current" class="research-links__list">
            <li v-for="item in current.items" :key="item.id">
                <div>
                    <strong>{{ item.label.trim() || 'Без названия' }}</strong
                    ><small
                        >{{ linkKinds[item.kind] }} · {{ linkRoles[item.kind][item.role] }} ·
                        порядок {{ item.position }}</small
                    >
                    <p v-if="item.locator">{{ item.locator }}</p>
                </div>
                <button
                    v-if="editable"
                    type="button"
                    class="button button--outline"
                    :disabled="busy || !!pending"
                    :aria-label="'Удалить связь: ' + (item.label.trim() || 'Без названия')"
                    @click="unlink(item)"
                >
                    Убрать связь
                </button>
            </li>
        </ul>
        <details v-if="editable" v-show="current" @toggle="onOpen">
            <summary>Добавить связь</summary>
            <fieldset :disabled="busy || !!pending || !current">
                <label
                    >Тип материала
                    <select v-model="kind" aria-label="Тип материала" @change="changeKind">
                        <option v-for="(label, key) in linkKinds" :key="key" :value="key">
                            {{ label }}
                        </option>
                    </select></label
                >
                <label
                    >Существующий материал
                    <select v-model="target" aria-label="Существующий материал">
                        <option value="">Выберите материал</option>
                        <option v-for="option in available" :key="option.id" :value="option.id">
                            {{ option.label.trim() || 'Без названия' }}
                        </option>
                    </select></label
                >
                <button
                    v-if="before"
                    type="button"
                    class="button button--outline"
                    @click="optionsPage(true)"
                >
                    Ещё материалы
                </button>
                <label
                    >Назначение
                    <select v-model="role" aria-label="Назначение связи">
                        <option v-for="(label, key) in linkRoles[kind]" :key="key" :value="key">
                            {{ label }}
                        </option>
                    </select></label
                >
                <label
                    >Порядок <input v-model="position" type="number" min="0" max="10000" step="1"
                /></label>
                <label
                    >Глава / часть / локатор (личная пометка)
                    <textarea v-model="locator" rows="2" maxlength="1000" />
                </label>
                <button
                    type="button"
                    class="button button--primary"
                    :disabled="
                        !target || !Number.isInteger(position) || position < 0 || position > 10000
                    "
                    @click="link"
                >
                    Связать
                </button>
            </fieldset>
        </details>
        <button
            v-if="pending"
            type="button"
            class="button button--primary"
            :disabled="busy"
            @click="submit"
        >
            Проверить и повторить связь
        </button>
    </section>
</template>
<script setup>
import { computed, onMounted, onBeforeUnmount, ref, watch } from 'vue';
import {
    linkKinds,
    linkRoles,
    validLinkSet,
    validLinkOptions,
    confirmsLinkMutation
} from '@/domain/editor-research-links.mjs';
const props = defineProps({
    actor: { type: String, required: true },
    researchId: { type: String, required: true },
    editable: Boolean
});
const emit = defineEmits(['session-expired', 'working', 'dirty']);
const base = '/api/editor/researches/' + props.researchId;
const current = ref(null),
    busy = ref(false),
    pending = ref(null),
    error = ref(''),
    notice = ref(''),
    kind = ref('work'),
    target = ref(''),
    role = ref('primary'),
    position = ref(0),
    locator = ref(''),
    options = ref([]),
    before = ref(null);
const available = computed(() =>
    options.value.filter(
        o => !current.value?.items.some(r => r.kind === kind.value && r.target_id === o.id)
    )
);
const working = computed(() => busy.value || !!pending.value);
watch(working, v => emit('working', v), { flush: 'sync' });
watch(locator, v => emit('dirty', v !== ''), { flush: 'sync' });
let scope = null,
    minimumVersion = 0;
function clearOptions() {
    options.value = [];
    before.value = null;
    target.value = '';
}
function clearPrivileged() {
    current.value = null;
    clearOptions();
}
async function access() {
    const response = await fetch('/api/editor/me', {
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        signal: controller.signal
    });
    const me = await response.json().catch(() => null);
    if (!alive) throw new Error('stale');
    if (
        response.status === 401 ||
        (response.ok && typeof me?.uid === 'string' && me.uid !== props.actor)
    )
        throw new Denied(401, 'research_actor_mismatch');
    if (
        !response.ok ||
        me?.uid !== props.actor ||
        typeof me.role !== 'string' ||
        !Array.isArray(me.permissions) ||
        !me.permissions.includes('read')
    ) {
        clearPrivileged();
        throw new Denied(response.ok ? 403 : response.status);
    }
    const signature = JSON.stringify([me.role, [...me.permissions].sort()]);
    if (scope !== null && scope !== signature) clearPrivileged();
    scope = signature;
    return signature;
}
async function guardedCall(path, method = 'GET', body) {
    const before = await access();
    const result = await call(path, method, body);
    if ((await access()) !== before) throw new Error('authorization changed');
    return result;
}
let alive = true;
const controller = new AbortController();
class Denied extends Error {
    constructor(status, code) {
        super(String(status));
        this.status = status;
        this.code = code;
    }
}
async function call(path, method = 'GET', body) {
    const response = await fetch(base + path, {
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
    const data = await response.json().catch(() => null);
    if (!alive) throw new Error('stale');
    if (!response.ok) throw new Denied(response.status, data?.code);
    if (data === null) throw new Error('invalid response');
    return data;
}
function fail(f) {
    if (f.status === 401 || f.code === 'research_actor_mismatch') {
        clearPrivileged();
        pending.value = null;
        emit('session-expired');
        return;
    }
    error.value =
        {
            403: 'Недостаточно полномочий.',
            404: 'Материал недоступен.',
            409: 'Связи изменились. Обновите список перед следующим действием.',
            422: 'Проверьте параметры связи.'
        }[f.status] || 'Нет подтверждения результата. Повторите тот же запрос.';
}
async function work(fn) {
    if (!alive || busy.value) return;
    busy.value = true;
    error.value = '';
    notice.value = '';
    try {
        await fn();
    } catch (f) {
        if (alive) fail(f);
    } finally {
        if (alive) busy.value = false;
    }
}
function apply(row) {
    if (!validLinkSet(row, props.researchId) || row.version < minimumVersion)
        throw new Error('invalid links');
    current.value = row;
    minimumVersion = row.version;
    pending.value = null;
}
function load() {
    if (busy.value || pending.value) return;
    clearPrivileged();
    return work(async () => {
        const signature = await access();
        const row = await call('/links');
        const data = await call('/link-options?' + new URLSearchParams({ kind: kind.value }));
        if ((await access()) !== signature || !validLinkOptions(data))
            throw new Error('invalid refresh');
        apply(row);
        options.value = data.items;
        before.value = data.before;
    });
}
function optionsPage(more = false) {
    return work(async () => {
        const q = new URLSearchParams({ kind: kind.value });
        if (more && before.value) q.set('before', before.value);
        const data = await guardedCall('/link-options?' + q);
        if (!current.value) throw new Error('authorization changed; refresh');
        if (!validLinkOptions(data)) throw new Error('invalid options');
        options.value = more
            ? [...options.value, ...data.items.filter(x => !options.value.some(o => o.id === x.id))]
            : data.items;
        before.value = data.before;
    });
}
function changeKind() {
    target.value = '';
    role.value = Object.keys(linkRoles[kind.value])[0];
    options.value = [];
    before.value = null;
    void optionsPage();
}
function onOpen(event) {
    if (event.target.open && !options.value.length) void optionsPage();
}
function link() {
    if (
        !props.editable ||
        working.value ||
        !current.value ||
        !available.value.some(x => x.id === target.value)
    )
        return;
    pending.value = {
        operation: 'link',
        expected_version: current.value.version,
        kind: kind.value,
        target_id: target.value,
        role: role.value,
        position: position.value,
        locator: locator.value
    };
    void submit();
}
function unlink(item) {
    if (
        !props.editable ||
        working.value ||
        !current.value ||
        !current.value.items.some(x => x.id === item.id)
    )
        return;
    pending.value = {
        operation: 'unlink',
        expected_version: current.value.version,
        link_id: item.id
    };
    void submit();
}
function submit() {
    return work(async () => {
        const attempt = pending.value;
        if (!attempt) return;
        try {
            const row = await guardedCall('/links', 'PUT', attempt);
            if (!confirmsLinkMutation(row, props.researchId, attempt))
                throw new Error('invalid acknowledgement');
            apply(row);
            target.value = '';
            if (attempt.operation === 'link' && locator.value === attempt.locator)
                locator.value = '';
            notice.value = 'Связи сохранены.';
        } catch (f) {
            if (f instanceof Denied && f.status === 409 && f.code !== 'research_actor_mismatch') {
                const row = await guardedCall('/links');
                if (!validLinkSet(row, props.researchId) || row.version < minimumVersion)
                    throw new Error('invalid reconciliation');
                if (confirmsLinkMutation(row, props.researchId, attempt)) {
                    apply(row);
                    target.value = '';
                    if (attempt.operation === 'link' && locator.value === attempt.locator)
                        locator.value = '';
                    notice.value = 'Изменение связи подтверждено.';
                    return;
                }
            }
            if (f instanceof Denied && [403, 404, 409, 422].includes(f.status))
                pending.value = null;
            throw f;
        }
    });
}
onMounted(load);
onBeforeUnmount(() => {
    alive = false;
    controller.abort();
    emit('working', false);
    emit('dirty', false);
});
</script>
<style scoped>
.research-links {
    margin-top: 20px;
    padding-top: 12px;
    border-top: 1px solid var(--editor-border, #d2d1cb);
    min-width: 0;
}
.research-links__list {
    list-style: none;
    padding: 0;
    display: grid;
    gap: 8px;
}
.research-links__list li {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: start;
    gap: 8px;
    padding: 12px;
    background: white;
    border: 1px solid #b5c3b9;
    border-radius: 5px;
    overflow-wrap: anywhere;
}
.research-links__list small {
    display: block;
    color: #465b4d;
    margin-top: 3px;
}
.research-links__list p {
    white-space: pre-wrap;
    margin: 8px 0 0;
}
.research-links fieldset {
    display: grid;
    gap: 10px;
    padding: 8px 0;
    border: 0;
    min-width: 0;
}
.research-links label {
    display: grid;
    gap: 4px;
    min-width: 0;
}
.research-links input,
.research-links select,
.research-links textarea {
    font: inherit;
    width: 100%;
    max-width: 100%;
    box-sizing: border-box;
    padding: 9px;
    border: 1px solid #939b95;
    border-radius: 4px;
    background: white;
    color: #24312a;
}
.research-links__error {
    color: #8b2525;
}
</style>
