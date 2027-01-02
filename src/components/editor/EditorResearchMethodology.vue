<template>
    <section class="research-methodology" aria-labelledby="research-methodology-title">
        <h3 id="research-methodology-title">Методология исследования</h3>
        <p>
            Закреплена конкретная версия. Новая редакция справочника не заменяет её автоматически.
        </p>
        <p v-if="error" role="alert" class="research-methodology__error">{{ error }}</p>
        <p v-if="notice" role="status">{{ notice }}</p>
        <button
            class="button button--outline"
            type="button"
            :disabled="busy || !!pending"
            @click="load"
        >
            Обновить методологию
        </button>
        <p v-if="current && !current.items.length">Редакции ещё не закреплены.</p>
        <ul v-if="current" class="research-methodology__list">
            <li v-for="item in current.items" :key="item.id">
                <div>
                    <strong>{{ item.label }}</strong
                    ><small
                        >{{ item.kind === 'direction' ? 'Направление' : 'Методика' }} · версия
                        {{ item.target_version }}</small
                    >
                </div>
                <div class="research-methodology__actions">
                    <button
                        class="button button--outline"
                        type="button"
                        :disabled="busy || !!pending"
                        :aria-label="'Читать редакцию: ' + item.label"
                        @click="view(item)"
                    >
                        Читать редакцию</button
                    ><button
                        v-if="editable"
                        class="button button--outline"
                        type="button"
                        :disabled="busy || !!pending"
                        :aria-label="'Снять закрепление: ' + item.label"
                        @click="unpin(item)"
                    >
                        Снять
                    </button>
                </div>
            </li>
        </ul>
        <div v-if="snapshot" class="research-methodology__snapshot">
            <h4>{{ snapshot.name || snapshot.title }} · v{{ snapshot.version }}</h4>
            <p v-if="snapshot.direction_reference">
                Закреплённое направление: {{ snapshot.direction_reference.pinned_name }} · v{{
                    snapshot.direction_reference.pinned_version
                }}
            </p>
            <pre>{{ snapshot.description || snapshot.body }}</pre>
            <ul v-if="snapshot.checklist">
                <li v-for="(line, index) in snapshot.checklist" :key="index">{{ line }}</li>
            </ul>
        </div>
        <details v-if="editable && current" @toggle="onOpen">
            <summary>Закрепить направление или методику</summary>
            <fieldset :disabled="busy || !!pending">
                <label
                    >Категория
                    <select v-model="kind" aria-label="Категория методологии" @change="changeKind">
                        <option value="direction">Направление</option>
                        <option value="methodology">Методика / шаблон</option>
                    </select></label
                ><label
                    >Запись
                    <select v-model="target" aria-label="Запись методологии" @change="chooseTarget">
                        <option value="">Выберите запись</option>
                        <option v-for="row in available" :key="row.id" :value="row.id">
                            {{ row.label }}
                        </option>
                    </select></label
                ><button
                    v-if="before"
                    type="button"
                    class="button button--outline"
                    @click="optionsPage(true)"
                >
                    Ещё записи</button
                ><label
                    >Точная версия
                    <select v-model="version" aria-label="Точная версия">
                        <option :value="null">Выберите версию</option>
                        <option
                            v-for="v in versions"
                            :key="v.version"
                            :value="v.version"
                            :disabled="v.status !== 'active'"
                        >
                            Версия {{ v.version }}
                        </option>
                    </select></label
                ><button
                    v-if="versionsBefore"
                    type="button"
                    class="button button--outline"
                    @click="versionsPage(true)"
                >
                    Ещё версии</button
                ><button
                    type="button"
                    class="button button--primary"
                    :disabled="!target || !version"
                    @click="pin"
                >
                    Закрепить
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
            Проверить и повторить закрепление
        </button>
    </section>
</template>
<script setup>
import { computed, ref, watch, onMounted, onBeforeUnmount } from 'vue';
import {
    validEntryList,
    validEntryHistory,
    validMethodEntry,
    validPinSet,
    confirmsPinChange
} from '@/domain/editor-methodology.mjs';
const props = defineProps({
    actor: { type: String, required: true },
    role: { type: String, required: true },
    researchId: { type: String, required: true },
    permissions: { type: Array, required: true },
    editable: Boolean
});
const emit = defineEmits(['session-expired', 'working']);
const base = '/api/editor/researches/' + props.researchId + '/methodology';
const register = '/api/editor/methodology/';
const current = ref(null),
    busy = ref(false),
    pending = ref(null),
    error = ref(''),
    notice = ref(''),
    kind = ref('direction'),
    target = ref(''),
    version = ref(null),
    options = ref([]),
    before = ref(null),
    versions = ref([]),
    versionsBefore = ref(null),
    snapshot = ref(null);
const available = computed(() =>
    options.value.filter(
        o => !current.value?.items.some(r => r.kind === kind.value && r.target_id === o.id)
    )
);
const working = computed(() => busy.value || !!pending.value);
watch(working, v => emit('working', v));
let alive = true,
    generation = 0,
    minimumVersion = 0;
const controller = new AbortController();
class Denied extends Error {
    constructor(status, code) {
        super(String(status));
        this.status = status;
        this.code = code;
    }
}
async function call(path, method = 'GET', body) {
    const own = generation;
    const r = await fetch(path, {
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
    const d = await r.json().catch(() => null);
    if (!alive || own !== generation) throw new Error('stale');
    if (r.status === 403) await verifyActor();
    if (!r.ok) throw new Denied(r.status, d?.code);
    if (d === null) throw new Error('invalid response');
    await verifyActor();
    if (!alive || own !== generation) throw new Error('stale');
    return d;
}
async function verifyActor() {
    const r = await fetch('/api/editor/me', {
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        signal: controller.signal
    });
    const d = await r.json().catch(() => null);
    if (!alive) throw new Error('stale');
    if (!r.ok) throw new Denied(r.status);
    if (!d || !Array.isArray(d.permissions)) throw new Error('invalid actor');
    if (
        d.uid !== props.actor ||
        d.role !== props.role ||
        JSON.stringify([...d.permissions].sort()) !== JSON.stringify([...props.permissions].sort())
    )
        throw new Denied(409, 'research_actor_mismatch');
}
function fail(f) {
    if (f.status === 401 || f.code === 'research_actor_mismatch') {
        generation++;
        current.value = null;
        snapshot.value = null;
        pending.value = null;
        options.value = [];
        before.value = null;
        target.value = '';
        version.value = null;
        versions.value = [];
        versionsBefore.value = null;
        emit('session-expired');
        return;
    }
    error.value =
        {
            403: 'Недостаточно полномочий.',
            404: 'Редакция недоступна.',
            409: 'Закрепления изменились. Обновите список.',
            422: 'Проверьте параметры.'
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
    if (!validPinSet(row, props.researchId) || row.version < minimumVersion)
        throw new Error('invalid pins');
    current.value = row;
    minimumVersion = row.version;
    pending.value = null;
    snapshot.value = null;
}
function load() {
    if (busy.value || pending.value) return;
    current.value = null;
    snapshot.value = null;
    options.value = [];
    before.value = null;
    target.value = '';
    version.value = null;
    versions.value = [];
    versionsBefore.value = null;
    return work(async () => {
        const row = await call(base);
        await verifyActor();
        apply(row);
    });
}
function optionsPage(more = false) {
    return work(async () => {
        const data = await call(
            register + kind.value + (more && before.value ? '?before=' + before.value : '')
        );
        if (!validEntryList(data, kind.value)) throw new Error('invalid options');
        options.value = more ? [...options.value, ...data.items] : data.items;
        before.value = data.before;
    });
}
function changeKind() {
    target.value = '';
    version.value = null;
    versions.value = [];
    versionsBefore.value = null;
    options.value = [];
    before.value = null;
    void optionsPage();
}
function chooseTarget() {
    version.value = null;
    versions.value = [];
    versionsBefore.value = null;
    if (target.value) void versionsPage();
}
function versionsPage(more = false) {
    return work(async () => {
        const data = await call(
            register +
                kind.value +
                '/' +
                target.value +
                '/history' +
                (more && versionsBefore.value ? '?before=' + versionsBefore.value : '')
        );
        if (!validEntryHistory(data)) throw new Error('invalid versions');
        versions.value = more ? [...versions.value, ...data.items] : data.items;
        versionsBefore.value = data.before;
        if (!more) version.value = data.items.find(v => v.status === 'active')?.version ?? null;
    });
}
function onOpen(event) {
    if (event.target.open && !options.value.length) void optionsPage();
}
function pin() {
    if (
        !props.editable ||
        working.value ||
        !current.value ||
        !available.value.some(x => x.id === target.value) ||
        !versions.value.some(v => v.version === version.value && v.status === 'active')
    )
        return;
    pending.value = {
        operation: 'pin',
        expected_version: current.value.version,
        kind: kind.value,
        target_id: target.value,
        target_version: version.value
    };
    void submit();
}
function unpin(item) {
    if (!props.editable || working.value || !current.value) return;
    pending.value = {
        operation: 'unpin',
        expected_version: current.value.version,
        pin_id: item.id
    };
    void submit();
}
function submit() {
    return work(async () => {
        const attempt = pending.value;
        if (!attempt) return;
        const confirm = async row => {
            if (!confirmsPinChange(row, props.researchId, attempt))
                throw new Error('invalid receipt');
            await verifyActor();
            apply(row);
            target.value = '';
            version.value = null;
            versions.value = [];
            notice.value = 'Закрепления сохранены.';
        };
        try {
            await confirm(await call(base, 'PUT', attempt));
        } catch (f) {
            if (f instanceof Denied && f.status === 409 && f.code !== 'research_actor_mismatch') {
                const row = await call(base);
                if (!validPinSet(row, props.researchId) || row.version < current.value.version)
                    throw new Error('invalid reconciliation');
                if (confirmsPinChange(row, props.researchId, attempt)) {
                    await confirm(row);
                    return;
                }
            }
            if (f instanceof Denied && [403, 404, 409, 422].includes(f.status))
                pending.value = null;
            throw f;
        }
    });
}
function view(item) {
    return work(async () => {
        const row = await call(
            register + item.kind + '/' + item.target_id + '/history/' + item.target_version
        );
        if (
            !validMethodEntry(row, item.target_id, item.kind) ||
            row.version !== item.target_version
        )
            throw new Error('invalid pinned version');
        await verifyActor();
        snapshot.value = row;
    });
}
onMounted(load);
onBeforeUnmount(() => {
    alive = false;
    generation++;
    controller.abort();
    emit('working', false);
});
</script>
<style scoped>
.research-methodology {
    margin-top: 20px;
    padding-top: 12px;
    border-top: 1px solid var(--editor-border, #d2d1cb);
    min-width: 0;
}
.research-methodology__list {
    list-style: none;
    padding: 0;
    display: grid;
    gap: 8px;
}
.research-methodology__list > li {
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
.research-methodology__list small {
    display: block;
    color: #465b4d;
    margin-top: 3px;
}
.research-methodology__actions {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
}
.research-methodology fieldset {
    display: grid;
    gap: 10px;
    padding: 8px 0;
    border: 0;
    min-width: 0;
}
.research-methodology label {
    display: grid;
    gap: 4px;
    min-width: 0;
}
.research-methodology select {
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
.research-methodology__error {
    color: #8b2525;
}
.research-methodology__snapshot {
    background: white;
    padding: 12px;
    overflow-wrap: anywhere;
}
.research-methodology__snapshot pre {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
}
</style>
