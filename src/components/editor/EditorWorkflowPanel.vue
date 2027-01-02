<template>
    <section class="workflow-panel" aria-label="Редакционная проверка">
        <h3>Редакционная проверка и расписание</h3>
        <p v-if="loading" role="status">Загружаем состояние…</p>
        <p v-if="error" role="alert">{{ error }}</p>
        <button
            v-if="error"
            type="button"
            class="button button--outline"
            :disabled="loading || busy"
            @click="load"
        >
            Обновить состояние проверки
        </button>
        <template v-if="state">
            <p class="muted" role="status">
                {{ labels[state.status] || 'Неизвестное состояние' }} · рабочая редакция
                {{ version }}
                <template v-if="state.reviewed_version !== null">
                    · проверка редакции {{ state.reviewed_version }}</template
                >
            </p>
            <p v-if="state.required" class="muted">
                Перед публикацией требуется явное утверждение сохранённой редакции.
            </p>
            <p v-if="state.scheduled_at" class="muted">
                Назначено: {{ formatUtc(state.scheduled_at) }} UTC.
                <template v-if="state.status === 'scheduled'"
                    >Только утверждённая неизменная версия; просроченное расписание проверяется
                    планировщиком.</template
                >
            </p>
            <p v-if="state.status === 'stale'" role="status">
                Редакция или состояние публикации изменились. Требуется новая проверка.
            </p>
            <p v-if="state.note">{{ state.note }}</p>
            <p v-if="!ready" class="muted">
                Сохраните изменения, чтобы принять решение для точной версии.
            </p>
            <div v-if="available.length" class="workflow-actions">
                <label for="workflow-note">Основание решения</label>
                <textarea
                    id="workflow-note"
                    v-model="note"
                    :disabled="!canAct"
                    maxlength="1000"
                    rows="2"
                ></textarea>
                <label v-if="available.includes('schedule')" for="workflow-time"
                    >Дата и время публикации (местное время; хранится UTC)</label
                >
                <input
                    v-if="available.includes('schedule')"
                    id="workflow-time"
                    v-model="scheduleTime"
                    :disabled="!canAct"
                    type="datetime-local"
                />
                <label
                    v-if="
                        imageCount &&
                        (available.includes('approve') || available.includes('schedule'))
                    "
                >
                    <input type="checkbox" v-model="imageConsent" :disabled="!canAct" />
                    Подтверждаю публикацию копий иллюстраций проверенной редакции.
                </label>
                <p
                    v-if="
                        available.includes('schedule') &&
                        readability?.requires_review &&
                        !state.readability_reviewed
                    "
                    class="muted"
                    role="status"
                >
                    Для расписания отзовите прежнее решение и утвердите точную редакцию с основанием
                    проверки читабельности.
                </p>
                <div class="workflow-buttons">
                    <button
                        v-for="action in available"
                        :key="action"
                        type="button"
                        class="button button--outline"
                        :disabled="
                            !canAct ||
                            (action === 'approve' &&
                                readability?.requires_review &&
                                !readabilityReason.trim()) ||
                            (action === 'schedule' &&
                                readability?.requires_review &&
                                !state.readability_reviewed) ||
                            (action === 'reject' && !note.trim()) ||
                            (action === 'schedule' && !scheduleTime) ||
                            (imageCount &&
                                ['approve', 'schedule'].includes(action) &&
                                !imageConsent)
                        "
                        @click="submit(action)"
                    >
                        {{ actions[action] }}
                    </button>
                </div>
            </div>
            <details v-if="state.history.length">
                <summary>Последние решения (до 30)</summary>
                <ol class="workflow-history">
                    <li v-for="entry in state.history" :key="entry.workflow_version">
                        {{ actions[entry.action] || labels[entry.status] || entry.action }} ·
                        редакция {{ entry.draft_version }} · {{ formatUtc(entry.created_at) }} UTC ·
                        {{
                            entry.actor_kind === 'scheduler'
                                ? 'Планировщик'
                                : entry.actor_label || entry.actor_uid || 'Редактор'
                        }}
                        <span v-if="entry.note"> · {{ entry.note }}</span>
                    </li>
                </ol>
            </details>
        </template>
    </section>
</template>

<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue';
const props = defineProps({
    path: { type: String, required: true },
    publicationId: { type: String, required: true },
    version: { type: Number, required: true },
    stateVersion: { type: Number, required: true },
    publicationState: { type: String, required: true },
    publishedVersion: { type: Number, default: null },
    permissions: { type: Array, default: () => [] },
    actorUid: { type: String, default: null },
    ready: { type: Boolean, default: false },
    imageCount: { type: Number, default: 0 },
    readability: { type: Object, default: null },
    readabilityReason: { type: String, default: '' },
    request: { type: Function, required: true }
});
const emit = defineEmits(['state', 'expired']);
const labels = {
    none: 'Не отправлено на проверку',
    submitted: 'На проверке',
    approved: 'Утверждено',
    rejected: 'Отклонено',
    withdrawn: 'Отозвано',
    scheduled: 'Запланировано',
    published: 'Опубликовано',
    stale: 'Решение устарело',
    failed: 'Публикация не выполнена'
};
const actions = {
    submit: 'Отправить на проверку',
    approve: 'Утвердить редакцию',
    readability_ack_v1: 'Проверка читабельности',
    reject: 'Отклонить редакцию',
    withdraw: 'Отозвать решение',
    schedule: 'Запланировать публикацию',
    publish: 'Публикация',
    stale: 'Редакция изменена',
    failed: 'Не выполнено'
};
const state = ref(null),
    loading = ref(false),
    busy = ref(false),
    error = ref(''),
    note = ref(''),
    scheduleTime = ref(''),
    imageConsent = ref(false);
let serial = 0;
function formatUtc(value) {
    const stamp = new Date(value);
    return Number.isNaN(stamp.valueOf()) ? '—' : stamp.toISOString().slice(0, 16).replace('T', ' ');
}
function accept(body) {
    if (
        !body ||
        body.publication_id !== props.publicationId.toLowerCase() ||
        body.draft_version !== props.version ||
        body.state_version !== props.stateVersion ||
        !Number.isSafeInteger(body.workflow_version) ||
        body.workflow_version < 0 ||
        typeof body.required !== 'boolean' ||
        !Object.hasOwn(labels, body.status) ||
        !Array.isArray(body.history)
    )
        throw new Error('Состояние редакционной проверки изменилось. Обновите рабочую редакцию.');
    state.value = body;
    emit('state', body);
}
async function load() {
    const generation = ++serial;
    loading.value = true;
    error.value = '';
    state.value = null;
    emit('state', null);
    try {
        const response = await props.request(props.path + '/workflow');
        if (generation !== serial) return;
        if (response.status === 401) {
            emit('expired');
            return;
        }
        if (response.status !== 200)
            throw new Error('Не удалось получить состояние редакционной проверки.');
        accept(response.body);
    } catch (failure) {
        if (generation === serial)
            error.value = failure.message || 'Не удалось получить состояние редакционной проверки.';
    } finally {
        if (generation === serial) loading.value = false;
    }
}
const canAct = computed(
    () =>
        props.ready &&
        !busy.value &&
        !loading.value &&
        !!state.value &&
        props.publicationState !== 'archived'
);
const available = computed(() => {
    const s = state.value;
    if (!s) return [];
    const result = [];
    if (
        props.permissions.includes('write') &&
        ['none', 'rejected', 'withdrawn', 'published', 'stale', 'failed'].includes(s.status) &&
        !(props.publicationState === 'published' && props.publishedVersion === props.version)
    )
        result.push('submit');
    if (props.permissions.includes('review') && s.status === 'submitted')
        result.push('approve', 'reject');
    if (props.permissions.includes('publish') && s.status === 'approved') result.push('schedule');
    if (
        props.permissions.includes('write') &&
        (s.submitted_by === props.actorUid || props.permissions.includes('publish')) &&
        ['submitted', 'approved', 'scheduled', 'stale'].includes(s.status)
    )
        result.push('withdraw');
    return result;
});
async function submit(operation) {
    if (!canAct.value || !available.value.includes(operation)) return;
    const generation = serial;
    const body = {
        operation,
        expected_version: props.version,
        expected_state_version: props.stateVersion,
        expected_workflow_version: state.value.workflow_version,
        note: note.value.trim()
    };
    if (operation === 'approve' && props.readabilityReason.trim())
        body.readability_reason = props.readabilityReason.trim();
    if (['approve', 'schedule'].includes(operation))
        body.include_images = !!props.imageCount && imageConsent.value;
    if (operation === 'schedule') {
        const stamp = new Date(scheduleTime.value);
        if (Number.isNaN(stamp.valueOf()) || stamp <= new Date()) {
            error.value = 'Укажите будущее время.';
            return;
        }
        body.scheduled_at = stamp.toISOString();
        if (
            !window.confirm(
                'Запланировать публикацию утверждённой редакции ' +
                    props.version +
                    ' на ' +
                    formatUtc(body.scheduled_at) +
                    ' UTC?'
            )
        )
            return;
    }
    busy.value = true;
    error.value = '';
    try {
        const response = await props.request(props.path + '/workflow', 'POST', body);
        if (generation !== serial) return;
        if (response.status === 401) {
            emit('expired');
            return;
        }
        if (response.status === 422 && response.body?.code === 'readability_review_required') {
            error.value = response.body.detail;
            return;
        }
        if (response.status !== 200)
            throw new Error(
                response.body?.detail || 'Решение не принято. Проверьте текущее состояние.'
            );
        accept(response.body);
        note.value = '';
        scheduleTime.value = '';
        imageConsent.value = false;
    } catch (failure) {
        if (generation === serial) {
            state.value = null;
            emit('state', null);
            error.value = failure.message || 'Исход решения неизвестен. Обновите состояние.';
        }
    } finally {
        busy.value = false;
    }
}
watch(
    () => [props.path, props.version, props.stateVersion],
    () => {
        imageConsent.value = false;
        note.value = '';
        scheduleTime.value = '';
        load();
    },
    { immediate: true }
);
onBeforeUnmount(() => {
    serial++;
});
</script>

<style scoped>
.workflow-panel {
    margin: 1rem 0;
    padding: 1rem;
    border: 1px solid currentColor;
    border-radius: 0.5rem;
    overflow-wrap: anywhere;
    min-width: 0;
}
.workflow-panel h3 {
    margin-top: 0;
}
.workflow-actions {
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
    min-width: 0;
}
.workflow-actions textarea,
.workflow-actions input[type='datetime-local'] {
    max-width: 100%;
    box-sizing: border-box;
    font: inherit;
}
.workflow-buttons {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
}
.workflow-history {
    padding-inline-start: 1.4rem;
}
.workflow-history li {
    margin: 0.3rem 0;
}
</style>
