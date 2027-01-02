<template>
    <section class="research" aria-label="Личные исследования">
        <p>Личная мастерская. Исследования и их история не публикуются автоматически.</p>
        <p v-if="notice" role="status">{{ notice }}</p>
        <p v-if="error" role="alert" class="research__error">{{ error }}</p>
        <template v-if="!form">
            <EditorPrivateSearch
                v-if="!route.query.research"
                :actor="actor"
                :role="role"
                :permissions="permissions"
                @session-expired="$emit('session-expired')"
            />
            <div class="research__actions">
                <button
                    v-if="canCreate"
                    class="button button--primary"
                    :disabled="busy"
                    @click="start"
                >
                    Новое исследование
                </button>
                <button class="button button--outline" :disabled="busy" @click="loadList()">
                    Обновить
                </button>
            </div>
            <div class="research__shortcuts">
                <button
                    type="button"
                    class="button button--outline"
                    :disabled="busy"
                    @click="showArchive"
                >
                    Архив исследований
                </button>
                <RouterLink
                    class="button button--outline"
                    :to="{
                        name: 'editor-drafts',
                        query: { section: 'notes', note_status: 'trashed' }
                    }"
                    >Корзина заметок</RouterLink
                >
                <RouterLink class="button button--outline" :to="{ name: 'editor-collections' }"
                    >Циклы</RouterLink
                >
                <button
                    v-if="route.query.research"
                    type="button"
                    class="button button--outline"
                    :disabled="busy"
                    @click="close"
                >
                    К списку
                </button>
            </div>
            <div class="research__filters">
                <label
                    >Состояние
                    <select
                        aria-label="Состояние"
                        v-model="filterStatus"
                        :disabled="busy"
                        @change="loadList()"
                    >
                        <option value="">Все</option>
                        <option v-for="(label, state) in states" :key="state" :value="state">
                            {{ label }}
                        </option>
                    </select>
                </label>
                <label
                    >Приоритет
                    <input
                        v-model="filterPriority"
                        type="number"
                        min="0"
                        max="100"
                        placeholder="Все"
                        :disabled="busy"
                        @change="loadList()"
                    />
                </label>
            </div>
            <p v-if="busy" role="status">Загрузка…</p>
            <p v-else-if="!rows.length && !error && !route.query.research">
                Исследований пока нет.
            </p>
            <ul v-if="!route.query.research" class="research__list">
                <li v-for="row in rows" :key="row.id">
                    <button
                        class="research__item"
                        :disabled="busy"
                        @click="navigateResearch(row.id)"
                    >
                        <strong>{{
                            row.title.trim() || row.label.trim() || 'Без названия'
                        }}</strong>
                        <span
                            >{{ states[row.status] }} ·
                            {{
                                row.priority === null
                                    ? 'Без приоритета'
                                    : 'Приоритет ' + row.priority
                            }}
                            · v{{ row.version }}</span
                        >
                    </button>
                </li>
            </ul>
            <button
                v-if="before"
                class="button button--outline"
                :disabled="busy"
                @click="loadList(true)"
            >
                Ещё
            </button>
        </template>
        <template v-else>
            <div class="research__actions">
                <button
                    class="button button--outline"
                    :disabled="busy || pending || linkWorking || methodWorking"
                    @click="close"
                >
                    К списку
                </button>
                <span v-if="current && !checkingPane">Версия {{ current.version }}</span>
                <span v-if="changed">Есть несохранённые изменения</span>
            </div>
            <div
                v-if="current"
                class="workspace-tabs"
                role="tablist"
                :aria-busy="checkingPane"
                aria-label="Разделы исследования"
                ref="tabList"
                @keydown="tabsKey"
            >
                <button
                    v-for="(label, pane) in workspacePanes"
                    :key="pane"
                    :id="'workspace-tab-' + pane"
                    role="tab"
                    type="button"
                    :aria-selected="activePane === pane"
                    :aria-controls="'workspace-pane-' + pane"
                    :tabindex="activePane === pane ? 0 : -1"
                    @click="selectPane(pane)"
                >
                    {{ label }}
                </button>
            </div>
            <p v-if="checkingPane && paneBusy" role="status">Проверка доступа к вкладке…</p>
            <button
                v-if="checkingPane && !paneBusy"
                type="button"
                class="button button--outline"
                @click="verifyPane(workspaceQuery(route.query).pane)"
            >
                Повторить проверку вкладки
            </button>
            <div
                id="workspace-pane-overview"
                v-show="!checkingPane && activePane === 'overview'"
                role="tabpanel"
                aria-labelledby="workspace-tab-overview"
            >
                <form @submit.prevent="save">
                    <fieldset :disabled="!editable || busy || !!pending">
                        <label
                            >Название (необязательно) <input v-model="form.title" maxlength="255"
                        /></label>
                        <label
                            >Первоначальный замысел
                            <textarea
                                v-model="form.initial_intent"
                                maxlength="8000"
                                :readonly="!!current"
                                rows="3"
                            />
                        </label>
                        <small v-if="current">Исходный замысел сохранён неизменным.</small>
                        <label
                            >Тип
                            <select aria-label="Тип" v-model="form.type_id">
                                <option :value="null">Не выбран</option>
                                <option
                                    v-if="form.type_id && !types.some(t => t.id === form.type_id)"
                                    :value="form.type_id"
                                >
                                    Текущий тип
                                </option>
                                <option v-for="type in types" :key="type.id" :value="type.id">
                                    {{ type.name }}
                                </option>
                            </select>
                        </label>
                        <button
                            v-if="typeBefore"
                            type="button"
                            class="button button--outline"
                            @click="loadTypes(true)"
                        >
                            Ещё типы
                        </button>
                        <label
                            >Предмет <textarea v-model="form.subject" maxlength="2000" rows="2" />
                        </label>
                        <label
                            >Мотивация
                            <textarea v-model="form.motivation" maxlength="8000" rows="3" />
                        </label>
                        <label
                            >Обзор <textarea v-model="form.overview" maxlength="16000" rows="5" />
                        </label>
                        <label
                            >Следующий шаг
                            <textarea v-model="form.next_action" maxlength="4000" rows="2" />
                        </label>
                        <label
                            >Готовность и условия завершения
                            <textarea v-model="form.readiness" maxlength="4000" rows="3" />
                        </label>
                        <div class="research__filters">
                            <label
                                >Состояние
                                <select aria-label="Состояние" v-model="form.status">
                                    <option
                                        v-for="(label, state) in states"
                                        :key="state"
                                        :value="state"
                                        :disabled="state === 'archived'"
                                    >
                                        {{ label }}
                                    </option>
                                </select>
                            </label>
                            <label
                                >Ручной приоритет (0–100)
                                <input
                                    v-model="form.priority"
                                    type="number"
                                    min="0"
                                    max="100"
                                    step="1"
                                    placeholder="Не задан"
                                />
                            </label>
                        </div>
                    </fieldset>
                    <div class="research__actions">
                        <button
                            v-if="editable && !pending"
                            type="submit"
                            class="button button--primary"
                            :disabled="busy || !changed || !hasIdentity"
                        >
                            Сохранить
                        </button>
                        <button
                            v-if="pending"
                            type="button"
                            class="button button--primary"
                            :disabled="busy"
                            @click="submitPending"
                        >
                            Проверить и повторить запрос
                        </button>
                        <button
                            v-if="
                                current &&
                                canWrite &&
                                !changed &&
                                !pending &&
                                !linkDirty &&
                                !sourceDirty &&
                                !sourceWorking &&
                                !claimWorking &&
                                !claimDirty
                            "
                            type="button"
                            class="button button--outline"
                            :disabled="busy"
                            @click="lifecycle"
                        >
                            {{ current.status === 'archived' ? 'Восстановить' : 'В архив' }}
                        </button>
                        <button
                            v-if="current && !pending"
                            type="button"
                            class="button button--outline"
                            :disabled="busy"
                            @click="reload"
                        >
                            Обновить с сервера
                        </button>
                    </div>
                </form>
            </div>
            <div
                id="workspace-pane-methodology"
                v-if="current && visited.methodology"
                v-show="!checkingPane && activePane === 'methodology'"
                role="tabpanel"
                aria-labelledby="workspace-tab-methodology"
            >
                <EditorResearchMethodology
                    v-if="current"
                    :key="current.id"
                    :actor="actor"
                    :research-id="current.id"
                    :permissions="permissions"
                    :role="role"
                    :editable="canWrite && current.status !== 'archived' && !changed && !pending"
                    @session-expired="$emit('session-expired')"
                    @working="methodWorking = $event"
                />
            </div>
            <div
                id="workspace-pane-claims"
                v-if="current && visited.claims"
                v-show="!checkingPane && activePane === 'claims'"
                role="tabpanel"
                aria-labelledby="workspace-tab-claims"
            >
                <EditorResearchClaims
                    v-if="current"
                    :key="'claims:' + current.id"
                    :focus-id="canonicalUUID(route.query.claim) ? route.query.claim : ''"
                    :actor="actor"
                    :research-id="current.id"
                    :editable="canWrite && current.status !== 'archived' && !changed && !pending"
                    @session-expired="$emit('session-expired')"
                    @working="claimWorking = $event"
                    @dirty="claimDirty = $event"
                />
            </div>
            <div
                id="workspace-pane-sources"
                v-if="current && visited.sources"
                v-show="!checkingPane && activePane === 'sources'"
                role="tabpanel"
                aria-labelledby="workspace-tab-sources"
            >
                <EditorResearchSources
                    v-if="current"
                    :key="'sources:' + current.id"
                    :focus-id="canonicalUUID(route.query.witness) ? route.query.witness : ''"
                    :actor="actor"
                    :research-id="current.id"
                    :editable="canWrite && current.status !== 'archived' && !changed && !pending"
                    :can-create="canCreate"
                    @session-expired="$emit('session-expired')"
                    @working="sourceWorking = $event"
                    @dirty="sourceDirty = $event"
                />
            </div>
            <div
                id="workspace-pane-materials"
                v-if="current && visited.materials"
                v-show="!checkingPane && activePane === 'materials'"
                role="tabpanel"
                aria-labelledby="workspace-tab-materials"
            >
                <EditorResearchLinks
                    v-if="current"
                    :key="current.id"
                    :actor="actor"
                    :research-id="current.id"
                    :editable="canWrite && current.status !== 'archived' && !changed && !pending"
                    @session-expired="$emit('session-expired')"
                    @working="linkWorking = $event"
                    @dirty="linkDirty = $event"
                />
            </div>
            <div
                id="workspace-pane-history"
                v-if="current && visited.history"
                v-show="!checkingPane && activePane === 'history'"
                role="tabpanel"
                aria-labelledby="workspace-tab-history"
            >
                <details
                    v-if="current"
                    :key="current.id + ':' + current.version"
                    @toggle="historyOpen"
                >
                    <summary>История версий</summary>
                    <ul class="research__list">
                        <li v-for="item in revisions" :key="item.version">
                            <button
                                class="research__item"
                                :disabled="busy"
                                @click="openRevision(item.version)"
                            >
                                Версия {{ item.version }} · {{ operations[item.operation] }}
                            </button>
                        </li>
                    </ul>
                    <button
                        v-if="historyBefore"
                        class="button button--outline"
                        :disabled="busy"
                        @click="loadHistory(true)"
                    >
                        Ещё версии
                    </button>
                    <div v-if="snapshot" class="research__snapshot">
                        <h3>Версия {{ snapshot.version }}</h3>
                        <dl>
                            <template v-for="(label, key) in fieldLabels" :key="key"
                                ><dt>{{ label }}</dt>
                                <dd>{{ snapshot[key] || '—' }}</dd></template
                            >
                        </dl>
                        <p>
                            {{ states[snapshot.status] }} ·
                            {{ snapshot.priority ?? 'Без приоритета' }}
                        </p>
                    </div>
                </details>
            </div>
        </template>
    </section>
</template>
<script setup>
import { computed, onMounted, onBeforeUnmount, ref, watch, nextTick } from 'vue';
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute, useRouter } from 'vue-router';
import {
    workspacePanes,
    workspaceQuery,
    workspaceRoute,
    sameWorkspaceResearch
} from '@/domain/editor-workspace.mjs';
import EditorPrivateSearch from '@/components/editor/EditorPrivateSearch.vue';
import EditorResearchClaims from '@/components/editor/EditorResearchClaims.vue';
import EditorResearchSources from '@/components/editor/EditorResearchSources.vue';
import EditorResearchLinks from '@/components/editor/EditorResearchLinks.vue';
import EditorResearchMethodology from '@/components/editor/EditorResearchMethodology.vue';
import {
    canonicalUUID,
    snapshotVersion,
    snapshotTime,
    validResearchSnapshot,
    researchMutationMatches,
    sameSnapshotFields
} from '@/domain/editor-private-snapshot.mjs';
const props = defineProps({
    actor: { type: String, required: true },
    role: { type: String, required: true },
    permissions: { type: Array, required: true }
});
const emit = defineEmits(['session-expired', 'dirty']);
const base = '/api/editor/researches';
const route = useRoute(),
    router = useRouter(),
    tabList = ref(null),
    activePane = ref('overview'),
    visited = ref({ overview: true });
let paneScroll = {},
    mounted = false,
    paneCheckGeneration = 0;
const checkingPane = ref(false),
    paneBusy = ref(false);
const states = {
    idea: 'Идея',
    collecting: 'Сбор материалов',
    researching: 'Исследование',
    structuring: 'Структурирование',
    writing: 'Написание',
    proofreading: 'Вычитка',
    source_checking: 'Проверка источников',
    completed: 'Завершено',
    deferred: 'Отложено',
    archived: 'Архив'
};
const operations = {
    create: 'Создание',
    revise: 'Редактирование',
    archive: 'Архивирование',
    restore: 'Восстановление'
};
const fieldLabels = {
    title: 'Название',
    initial_intent: 'Первоначальный замысел',
    subject: 'Предмет',
    motivation: 'Мотивация',
    overview: 'Обзор',
    next_action: 'Следующий шаг',
    readiness: 'Готовность'
};
const blank = () => ({
    title: '',
    initial_intent: '',
    subject: '',
    motivation: '',
    overview: '',
    next_action: '',
    readiness: '',
    type_id: null,
    priority: null,
    status: 'idea'
});
const fields = row => Object.fromEntries(Object.keys(blank()).map(k => [k, row[k]]));
const form = ref(null),
    current = ref(null),
    rows = ref([]),
    before = ref(null),
    filterStatus = ref(''),
    filterPriority = ref('');
const types = ref([]),
    typeBefore = ref(null),
    busy = ref(false),
    error = ref(''),
    notice = ref(''),
    pending = ref(null),
    revisions = ref([]),
    historyBefore = ref(null),
    snapshot = ref(null);
const canWrite = computed(() => props.permissions.includes('write'));
const canCreate = computed(() => canWrite.value && props.permissions.includes('create'));
const editable = computed(() =>
    current.value ? canWrite.value && current.value.status !== 'archived' : canCreate.value
);
const normalized = () => ({
    ...form.value,
    title: form.value.title.trim() ? form.value.title : '',
    priority: form.value.priority === '' ? null : form.value.priority
});
const hasIdentity = computed(
    () => !!(form.value?.title?.trim() || form.value?.initial_intent?.trim())
);
const changed = computed(
    () =>
        !!form.value &&
        JSON.stringify(normalized()) !==
            JSON.stringify(current.value ? fields(current.value) : blank())
);
const linkWorking = ref(false),
    linkDirty = ref(false);
const methodWorking = ref(false),
    sourceWorking = ref(false),
    sourceDirty = ref(false),
    claimWorking = ref(false),
    claimDirty = ref(false);
const dirty = computed(
    () =>
        changed.value ||
        linkDirty.value ||
        sourceDirty.value ||
        sourceWorking.value ||
        claimWorking.value ||
        claimDirty.value ||
        !!pending.value ||
        linkWorking.value ||
        methodWorking.value ||
        (busy.value && !!form.value)
);
watch(dirty, v => emit('dirty', v), { flush: 'sync' });
let controller = new AbortController();
const routeLoading = ref(false);
let generation = 0,
    alive = true,
    creationUid = null;
class Denied extends Error {
    constructor(status, code) {
        super(String(status));
        this.status = status;
        this.code = code;
    }
}
async function call(path, method = 'GET', body) {
    const actor = props.actor,
        own = generation;
    const response = await fetch(base + path, {
        method,
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        signal: controller.signal,
        headers: {
            'X-Logos-Research-Actor': actor,
            ...(body ? { 'Content-Type': 'application/json' } : {})
        },
        body: body ? JSON.stringify(body) : undefined
    });
    if (!alive || own !== generation || actor !== props.actor) throw new Error('stale');
    if (!response.ok) {
        const data = await response.json().catch(() => null);
        if (!alive || own !== generation || actor !== props.actor) throw new Error('stale');
        throw new Denied(response.status, data?.code);
    }
    const data = await response.json();
    if (!alive || own !== generation || actor !== props.actor) throw new Error('stale');
    await verifyWorkspaceActor(own, actor);
    return data;
}
async function verifyWorkspaceActor(own = generation, actor = props.actor) {
    const me = await fetch('/api/editor/me', {
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        signal: controller.signal
    });
    const user = await me.json().catch(() => null);
    if (!alive || own !== generation || actor !== props.actor) throw new Error('stale');
    if (
        me.status === 401 ||
        (me.ok &&
            (user?.uid !== actor ||
                user?.role !== props.role ||
                !Array.isArray(user?.permissions) ||
                JSON.stringify([...user.permissions].sort()) !==
                    JSON.stringify([...props.permissions].sort())))
    )
        throw new Denied(409, 'research_actor_mismatch');
    if (!me.ok) throw new Denied(me.status);
}
function showError(failure) {
    if (failure.status === 401 || failure.code === 'research_actor_mismatch') {
        generation++;
        controller.abort();
        controller = new AbortController();
        busy.value = false;
        routeLoading.value = false;
        form.value = null;
        current.value = null;
        rows.value = [];
        types.value = [];
        clearHistory();
        resetPanes();
        pending.value = null;
        emit('session-expired');
        return;
    }
    error.value =
        {
            403: 'Недостаточно полномочий.',
            404: 'Исследование не найдено.',
            409: 'Сессия или версия изменилась. Несохранённые поля сохранены в форме; проверьте данные на сервере.',
            422: 'Проверьте поля и допустимые значения.'
        }[failure.status] || 'Не удалось получить подтверждение от сервера. Повторите проверку.';
}
async function work(fn, routeRead = false) {
    if (busy.value || !alive) return;
    const own = generation;
    busy.value = true;
    routeLoading.value = routeRead;
    error.value = '';
    notice.value = '';
    try {
        await fn();
    } catch (f) {
        if (alive && own === generation) showError(f);
    } finally {
        if (alive && own === generation) {
            busy.value = false;
            routeLoading.value = false;
        }
    }
}
function loadList(more = false, routeRead = false) {
    return work(async () => {
        const previous = more ? rows.value : [],
            cursor = more ? before.value : null;
        rows.value = [];
        before.value = null;
        const query = new URLSearchParams();
        if (filterStatus.value) query.set('status', filterStatus.value);
        if (filterPriority.value !== '') query.set('priority', String(filterPriority.value));
        if (cursor) query.set('before', cursor);
        const result = await call('?' + query.toString());
        if (
            !Array.isArray(result?.items) ||
            !(result.before === null || typeof result.before === 'string') ||
            !result.items.every(
                r =>
                    canonicalUUID(r.id) &&
                    typeof r.title === 'string' &&
                    typeof r.label === 'string' &&
                    Object.prototype.hasOwnProperty.call(states, r.status) &&
                    snapshotVersion(r.version) &&
                    snapshotTime(r.updated_at) &&
                    (r.priority === null ||
                        (Number.isInteger(r.priority) && r.priority >= 0 && r.priority <= 100))
            )
        )
            throw new Error('invalid list');
        rows.value = more
            ? [...previous, ...result.items.filter(r => !previous.some(x => x.id === r.id))]
            : result.items;
        before.value = result.before;
    }, routeRead);
}
async function typesPage(more = false) {
    const data = await call(
        '/types' +
            (more && typeBefore.value ? '?before=' + encodeURIComponent(typeBefore.value) : '')
    );
    types.value = more ? [...types.value, ...data.items] : data.items;
    typeBefore.value = data.next_before;
}
function loadTypes(more = false) {
    return work(() => typesPage(more));
}
function clearHistory() {
    revisions.value = [];
    historyBefore.value = null;
    snapshot.value = null;
}
function apply(row, preserve = false) {
    if (!validResearchSnapshot(row)) throw new Error('invalid snapshot');
    const draft = preserve ? form.value : fields(row);
    current.value = row;
    form.value = draft;
    pending.value = null;
    clearHistory();
}
function start() {
    if (busy.value || !canCreate.value) return;
    creationUid = crypto.randomUUID();
    resetPanes();
    current.value = null;
    form.value = blank();
    clearHistory();
    void loadTypes();
}
function open(id, routeRead = false) {
    return work(async () => {
        const row = await call('/' + id);
        if (
            !validResearchSnapshot(row, id) ||
            (current.value?.id === id && row.version < current.value.version)
        )
            throw new Error('invalid snapshot');
        apply(row);
        await typesPage();
    }, routeRead);
}
function resetPanes() {
    activePane.value = 'overview';
    visited.value = { overview: true };
    paneScroll = {};
    paneCheckGeneration++;
    checkingPane.value = false;
    paneBusy.value = false;
}
function activatePane(pane, remember = true) {
    if (activePane.value === pane) return;
    if (remember) paneScroll[activePane.value] = window.scrollY;
    activePane.value = pane;
    visited.value = { ...visited.value, [pane]: true };
    void nextTick(() => {
        const tab = tabList.value?.querySelector('#workspace-tab-' + pane);
        tab?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
        window.scrollTo({
            top: paneScroll[pane] ?? Math.max(0, window.scrollY),
            behavior: 'instant'
        });
    });
}
async function verifyPane(pane) {
    if (activePane.value === pane && !checkingPane.value) return;
    const token = ++paneCheckGeneration;
    if (!checkingPane.value) paneScroll[activePane.value] = window.scrollY;
    checkingPane.value = true;
    paneBusy.value = true;
    try {
        await verifyWorkspaceActor();
        if (!alive || token !== paneCheckGeneration) return;
        checkingPane.value = false;
        if (activePane.value === pane) {
            void nextTick(() =>
                window.scrollTo({ top: paneScroll[pane] ?? 0, behavior: 'instant' })
            );
        } else activatePane(pane, false);
    } catch (f) {
        if (alive && token === paneCheckGeneration) showError(f);
    } finally {
        if (alive && token === paneCheckGeneration) paneBusy.value = false;
    }
}
function navigateResearch(id) {
    if (!busy.value && canonicalUUID(id))
        void router.push({ query: workspaceRoute(route.query, id, 'overview') });
}
function selectPane(pane) {
    if (!current.value || !Object.prototype.hasOwnProperty.call(workspacePanes, pane)) return;
    if (activePane.value !== pane)
        void router.push({ query: workspaceRoute(route.query, current.value.id, pane) });
}
function tabsKey(event) {
    const keys = Object.keys(workspacePanes),
        i = keys.indexOf(activePane.value);
    const next =
        event.key === 'ArrowRight'
            ? (i + 1) % keys.length
            : event.key === 'ArrowLeft'
            ? (i + keys.length - 1) % keys.length
            : event.key === 'Home'
            ? 0
            : event.key === 'End'
            ? keys.length - 1
            : null;
    if (next === null) return;
    event.preventDefault();
    selectPane(keys[next]);
    void nextTick(() => tabList.value?.querySelector('#workspace-tab-' + keys[next])?.focus());
}
function showArchive() {
    filterStatus.value = 'archived';
    void loadList();
}
async function syncRoute() {
    if (!mounted || route.query.section !== 'research') return;
    const q = workspaceQuery(route.query);
    if (q.research && q.research === current.value?.id) {
        await verifyPane(q.pane);
        return;
    }
    // A route read is cancellable; its finally belongs only to its generation.
    // Hide the old private list before removing the card, including a failed/503 reload.
    generation++;
    controller.abort();
    controller = new AbortController();
    busy.value = false;
    routeLoading.value = false;
    rows.value = [];
    before.value = null;
    types.value = [];
    typeBefore.value = null;
    form.value = null;
    current.value = null;
    pending.value = null;
    clearHistory();
    resetPanes();
    if (q.research) {
        activePane.value = q.pane;
        visited.value = { overview: true, [q.pane]: true };
        await open(q.research, true);
    } else await loadList(false, true);
}
watch(
    () => [route.query.section, route.query.research, route.query.pane],
    () => {
        void syncRoute();
    }
);
function confirmLeave() {
    return (
        !pending.value &&
        !linkWorking.value &&
        !methodWorking.value &&
        !sourceWorking.value &&
        !claimWorking.value &&
        (!(changed.value || linkDirty.value || sourceDirty.value || claimDirty.value) ||
            window.confirm('Отменить несохранённые изменения исследования?'))
    );
}
function close() {
    if (route.query.research) {
        void router.push({ query: workspaceRoute(route.query, null, 'overview') });
        return;
    }
    if (!confirmLeave()) return;
    resetPanes();
    form.value = null;
    current.value = null;
    clearHistory();
    void loadList();
}
function reload() {
    if (!current.value || !confirmLeave()) return;
    void open(current.value.id);
}
function save() {
    if (!editable.value || !changed.value || !hasIdentity.value || pending.value || busy.value)
        return;
    const values = normalized();
    if (current.value) {
        delete values.initial_intent;
        pending.value = {
            path: '/' + current.value.id,
            method: 'PUT',
            body: { operation: 'revise', expected_version: current.value.version, fields: values },
            sent: { ...form.value }
        };
    } else
        pending.value = {
            path: '',
            method: 'POST',
            body: { ...values, uid: creationUid },
            sent: { ...form.value }
        };
    void submitPending();
}
function lifecycle() {
    if (
        !current.value ||
        changed.value ||
        linkDirty.value ||
        sourceDirty.value ||
        sourceWorking.value ||
        claimWorking.value ||
        claimDirty.value ||
        pending.value ||
        !canWrite.value
    )
        return;
    pending.value = {
        path: '/' + current.value.id,
        method: 'PUT',
        body: {
            operation: current.value.status === 'archived' ? 'restore' : 'archive',
            expected_version: current.value.version
        },
        sent: { ...form.value }
    };
    void submitPending();
}
function submitPending() {
    return work(async () => {
        const attempt = pending.value;
        if (!attempt) return;
        const changedDuring = () => JSON.stringify(form.value) !== JSON.stringify(attempt.sent);
        const confirm = async row => {
            if (attempt.method === 'POST') {
                const { uid, ...expected } = attempt.body;
                if (!validResearchSnapshot(row, uid))
                    throw new Error('invalid create acknowledgement');
                const original = row.version === 1 ? row : await call('/' + uid + '/history/1');
                if (
                    !validResearchSnapshot(original, uid) ||
                    original.version !== 1 ||
                    !sameSnapshotFields(original, expected) ||
                    original.previous_status !== null ||
                    row.initial_intent !== original.initial_intent ||
                    row.created_at !== original.created_at ||
                    changedDuring()
                )
                    throw new Error('unconfirmed original');
                apply(row);
                void router.replace({ query: workspaceRoute(route.query, row.id, 'overview') });
                notice.value =
                    row.version === 1
                        ? 'Исследование сохранено.'
                        : 'Исследование уже создано; исходная редакция подтверждена в истории.';
            } else {
                if (!researchMutationMatches(row, current.value, attempt.body))
                    throw new Error('invalid change acknowledgement');
                apply(row, attempt.body.operation === 'revise' && changedDuring());
                notice.value = 'Исследование сохранено.';
            }
        };
        try {
            await confirm(await call(attempt.path, attempt.method, attempt.body));
        } catch (f) {
            // A 2xx with a malformed/stale body is still uncertain, never a
            // success or permission to replace local data. Exact retry first.
            if (
                f instanceof Denied &&
                f.status === 409 &&
                f.code !== 'research_actor_mismatch' &&
                attempt.method === 'PUT'
            ) {
                const row = await call(attempt.path);
                if (
                    !validResearchSnapshot(row, current.value.id) ||
                    row.version < current.value.version
                )
                    throw new Error('invalid reconciliation');
                if (researchMutationMatches(row, current.value, attempt.body)) {
                    await confirm(row);
                    notice.value = 'Сохранение подтверждено.';
                    return;
                }
            }
            if (f instanceof Denied && [403, 404, 409, 422].includes(f.status))
                pending.value = null;
            throw f;
        }
    });
}
function loadHistory(more = false) {
    return work(async () => {
        const result = await call(
            '/' +
                current.value.id +
                '/history' +
                (more && historyBefore.value ? '?before=' + historyBefore.value : '')
        );
        revisions.value = more ? [...revisions.value, ...result.items] : result.items;
        historyBefore.value = result.before;
    });
}
function historyOpen(event) {
    if (event.target.open && !revisions.value.length) void loadHistory();
}
function openRevision(version) {
    return work(async () => {
        const row = await call('/' + current.value.id + '/history/' + version);
        if (!validResearchSnapshot(row, current.value.id) || row.version !== version)
            throw new Error('invalid revision');
        snapshot.value = row;
    });
}
onBeforeRouteLeave(() => (!busy.value || routeLoading.value) && confirmLeave());
onBeforeRouteUpdate((to, from) => {
    if (
        sameWorkspaceResearch(to, from) ||
        (to.query.section === 'research' &&
            from.query.section === 'research' &&
            workspaceQuery(to.query).research === current.value?.id &&
            !workspaceQuery(from.query).research)
    )
        return true;
    return (!busy.value || routeLoading.value) && confirmLeave();
});
function beforeUnload(event) {
    if (dirty.value) {
        event.preventDefault();
        event.returnValue = '';
    }
}
onMounted(() => {
    window.addEventListener('beforeunload', beforeUnload);
    mounted = true;
    void syncRoute();
});
onBeforeUnmount(() => {
    alive = false;
    mounted = false;
    generation++;
    controller.abort();
    window.removeEventListener('beforeunload', beforeUnload);
    emit('dirty', false);
});
</script>
<style scoped>
.research {
    background: var(--editor-surface, #f4f2ed);
    border: 1px solid var(--editor-border, #d2d1cb);
    border-radius: 8px;
    padding: clamp(12px, 3vw, 24px);
    min-width: 0;
}
.research__actions,
.research__filters {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    align-items: center;
    margin: 12px 0;
}
.research label {
    display: grid;
    gap: 5px;
    margin: 6px 0;
    min-width: 0;
}
.research input,
.research select,
.research textarea {
    width: 100%;
    max-width: 100%;
    box-sizing: border-box;
    font: inherit;
    padding: 9px;
    border: 1px solid #939b95;
    border-radius: 4px;
    background: white;
    color: #24312a;
}
.research fieldset {
    display: grid;
    gap: 8px;
    border: 0;
    padding: 0;
    min-width: 0;
}
.research__list {
    list-style: none;
    padding: 0;
    display: grid;
    gap: 8px;
}
.research__item {
    display: grid;
    gap: 5px;
    text-align: left;
    width: 100%;
    background: white;
    color: #23372b;
    border: 1px solid #b5c3b9;
    border-radius: 5px;
    padding: 12px;
    overflow-wrap: anywhere;
    cursor: pointer;
}
.research__error {
    color: #8b2525;
}
.research__snapshot {
    background: white;
    padding: 12px;
    overflow-wrap: anywhere;
}
.research__snapshot dt {
    font-weight: bold;
}
.research__snapshot dd {
    margin: 0 0 12px;
    white-space: pre-wrap;
}
.workspace-tabs {
    display: flex;
    gap: 4px;
    overflow-x: auto;
    max-width: 100%;
    margin-block: 12px;
    padding: 3px 1px;
    overscroll-behavior-inline: contain;
}
.workspace-tabs button {
    flex: 0 0 auto;
    min-height: 44px;
    padding: 8px 12px;
    border: 1px solid var(--editor-border, #d2d1cb);
    border-radius: 5px;
    background: white;
    color: #243b2c;
    font: inherit;
    white-space: nowrap;
    cursor: pointer;
}
.workspace-tabs button[aria-selected='true'] {
    background: #e2eee5;
    border-color: #427650;
    font-weight: 600;
}
.workspace-tabs button:focus-visible {
    outline: 2px solid #356f42;
    outline-offset: 1px;
}
.research__shortcuts {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-block: 8px;
}
[role='tabpanel'] {
    min-width: 0;
}
</style>
