<template>
    <section class="integration-grants" aria-label="Внешний помощник">
        <button
            type="button"
            class="button button--outline"
            :aria-expanded="opened"
            aria-controls="sites-grant-panel"
            @click="toggle"
        >
            Внешний помощник (Sites)
        </button>
        <div v-if="opened" id="sites-grant-panel" class="integration-grants__panel">
            <h3>Персональное подключение</h3>
            <p>
                Разрешение действует только для вашего аккаунта. Помощник не сможет публиковать,
                удалять материалы, управлять пользователями или загружать медиа.
            </p>
            <p v-if="error" role="alert">{{ error }}</p>
            <p v-if="notice" role="status">{{ notice }}</p>
            <p v-if="loading" role="status">Проверяем разрешения…</p>
            <template v-if="available">
                <fieldset
                    class="integration-grants__fields"
                    :disabled="busy || !!secret || unknown"
                >
                    <legend>Новое разрешение</legend>
                    <label
                        >Доступ
                        <select v-model="mode" aria-label="Доступ" @change="confirmed = false">
                            <option value="read">Чтение своих черновиков и рубрик</option>
                            <option value="drafts">Чтение и сохранение своих черновиков</option>
                        </select>
                    </label>
                    <label
                        >Срок действия
                        <select
                            v-model.number="hours"
                            aria-label="Срок действия"
                            @change="confirmed = false"
                        >
                            <option :value="1">1 час</option>
                            <option :value="4">4 часа</option>
                            <option :value="24">24 часа</option>
                        </select>
                    </label>
                    <label class="integration-grants__confirm"
                        ><input v-model="confirmed" type="checkbox" /> Я разрешаю личному помощнику
                        указанные действия до истечения срока или отзыва.</label
                    >
                    <button
                        type="button"
                        class="button button--primary"
                        :disabled="!confirmed || busy || !!secret || unknown"
                        @click="issue"
                    >
                        Выдать доступ
                    </button>
                </fieldset>
                <p v-if="unknown" role="status">
                    Сначала обновите список. Если разрешение создано, но ключ не получен, отзовите
                    его перед повторной выдачей.
                </p>
                <section
                    v-if="secret"
                    class="integration-grants__secret"
                    aria-label="Одноразовый ключ"
                >
                    <h4>Ключ показан только сейчас</h4>
                    <p>
                        Перенесите его в защищённое хранилище секретов своего Site. Не отправляйте в
                        чат или документ. При закрытии раздела ключ скрывается навсегда.
                    </p>
                    <label v-if="revealed"
                        >Ключ подключения<input
                            :value="secret"
                            readonly
                            autocomplete="off"
                            spellcheck="false"
                    /></label>
                    <div class="integration-grants__actions">
                        <button
                            v-if="!revealed"
                            type="button"
                            class="button button--outline"
                            :disabled="busy"
                            @click="reveal"
                        >
                            Показать ключ
                        </button>
                        <button
                            type="button"
                            class="button button--primary"
                            :disabled="busy"
                            @click="copy"
                        >
                            Скопировать ключ
                        </button>
                        <button
                            type="button"
                            class="button button--outline"
                            :disabled="busy"
                            @click="forget"
                        >
                            Скрыть ключ
                        </button>
                    </div>
                </section>
                <h4>Мои разрешения</h4>
                <p v-if="!items.length">Разрешений пока нет.</p>
                <ul v-else class="integration-grants__list" aria-label="Мои подключения">
                    <li v-for="item in items" :key="item.id">
                        <div>
                            <strong>{{
                                item.mode === 'drafts' ? 'Чтение и черновики' : 'Только чтение'
                            }}</strong
                            ><br /><small
                                >{{ label(item) }} · {{ formatDate(item.expires_at) }} · Осталось
                                запросов: {{ item.calls_remaining }}</small
                            >
                        </div>
                        <button
                            v-if="!item.revoked && !item.expired"
                            type="button"
                            class="button button--outline"
                            :disabled="busy || !!secret"
                            @click="revoke(item)"
                        >
                            Отозвать
                        </button>
                    </li>
                </ul>
                <button
                    type="button"
                    class="button button--outline"
                    :disabled="busy || !!secret || loading"
                    @click="load"
                >
                    Обновить список
                </button>
            </template>
            <button
                v-else-if="!loading && !retired"
                type="button"
                class="button button--outline"
                @click="load"
            >
                Повторить проверку
            </button>
        </div>
    </section>
</template>
<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue';
const emit = defineEmits(['session-changed']);
const opened = ref(false),
    available = ref(false),
    loading = ref(false),
    busy = ref(false),
    retired = ref(false),
    unknown = ref(false);
const items = ref([]),
    mode = ref('read'),
    hours = ref(1),
    confirmed = ref(false),
    secret = ref(''),
    revealed = ref(false),
    error = ref(''),
    notice = ref('');
const path = '/api/editor/integrations/sites-grants';
const uidPattern = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;
let owner = null,
    generation = 0,
    controller = null;
function current(token) {
    return opened.value && token === generation && !controller?.signal.aborted;
}
function forget() {
    secret.value = '';
    revealed.value = false;
}
function reset() {
    generation++;
    controller?.abort();
    controller = null;
    owner = null;
    items.value = [];
    available.value = false;
    busy.value = false;
    loading.value = false;
    retired.value = false;
    confirmed.value = false;
    unknown.value = false;
    forget();
    error.value = '';
    notice.value = '';
}
function toggle() {
    if (opened.value) {
        reset();
        opened.value = false;
    } else {
        opened.value = true;
        void load();
    }
}
function retire(token) {
    if (!current(token)) return;
    generation++;
    controller?.abort();
    controller = null;
    available.value = false;
    busy.value = false;
    loading.value = false;
    items.value = [];
    retired.value = true;
    confirmed.value = false;
    forget();
    error.value =
        'Учётная запись или полномочия изменились. Закройте раздел и откройте его заново.';
    emit('session-changed');
}
async function request(url, token, method = 'GET', payload = null) {
    if (!current(token)) throw Error();
    const headers = {};
    if (url.startsWith(path)) headers['X-Logos-Grant-Actor'] = owner;
    if (payload !== null) headers['Content-Type'] = 'application/json';
    const response = await fetch(url, {
        method,
        headers,
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        signal: controller?.signal,
        body: payload === null ? undefined : JSON.stringify(payload)
    });
    const body = await response.json().catch(() => null);
    if ([401, 403].includes(response.status)) {
        retire(token);
        throw Error();
    }
    return { status: response.status, body };
}
async function checkActor(token, initial = false) {
    const result = await request('/api/editor/me', token);
    if (!current(token)) return false;
    const actor = result.body;
    if (
        result.status !== 200 ||
        actor?.role !== 'admin' ||
        !uidPattern.test(actor?.uid || '') ||
        !['read', 'create', 'write'].every(v => actor.permissions?.includes(v)) ||
        (!initial && actor.uid !== owner)
    ) {
        retire(token);
        return false;
    }
    if (initial) owner = actor.uid;
    return true;
}
function valid(item) {
    return (
        item &&
        uidPattern.test(item.id) &&
        item.client === 'sites-personal' &&
        ['read', 'drafts'].includes(item.mode) &&
        typeof item.revoked === 'boolean' &&
        typeof item.expired === 'boolean' &&
        Number.isFinite(Date.parse(item.expires_at)) &&
        Number.isFinite(Date.parse(item.created_at)) &&
        Number.isSafeInteger(item.calls_remaining) &&
        item.calls_remaining >= 0 &&
        item.calls_remaining <= 300
    );
}
function safeList(body) {
    if (
        !Array.isArray(body?.items) ||
        body.items.length > 32 ||
        !body.items.every(valid) ||
        body.items.some(i => 'token' in i)
    )
        throw Error();
    return body.items;
}
function label(item) {
    return item.revoked ? 'Отозвано' : item.expired ? 'Истекло' : 'Активно';
}
function formatDate(value) {
    return new Date(value).toLocaleString('ru-RU');
}
function begin() {
    controller?.abort();
    controller = new AbortController();
    return ++generation;
}
async function load() {
    if (busy.value || loading.value || retired.value) return;
    const token = begin();
    loading.value = true;
    error.value = '';
    notice.value = '';
    forget();
    try {
        if (!(await checkActor(token, !owner))) return;
        const result = await request(path, token);
        if (!current(token)) return;
        if (result.status === 404) {
            available.value = false;
            error.value = 'Подключение пока выключено на сервере.';
            return;
        }
        if (result.status !== 200) throw Error();
        const next = safeList(result.body);
        if (!(await checkActor(token)) || !current(token)) return;
        items.value = next;
        available.value = true;
        unknown.value = false;
    } catch {
        if (current(token)) {
            available.value = false;
            error.value = 'Не удалось подтвердить разрешения. Повторите проверку.';
        }
    } finally {
        if (current(token)) loading.value = false;
    }
}
async function mutate(url, payload, action, target = null) {
    if (busy.value || loading.value || !available.value || retired.value) return;
    const token = begin();
    busy.value = true;
    error.value = '';
    notice.value = '';
    confirmed.value = false;
    try {
        if (!(await checkActor(token))) return;
        const result = await request(url, token, 'POST', payload);
        if (!current(token)) return;
        if (![200, 201].includes(result.status)) {
            if (result.status === 503) unknown.value = true;
            error.value =
                result.status === 429
                    ? 'Достигнут предел разрешений. Отзовите ненужные или дождитесь истечения срока.'
                    : 'Операция не подтверждена. Обновите список.';
            return;
        }
        if (!(await checkActor(token)) || !current(token)) return;
        if (!valid(result.body)) throw Error();
        if (action === 'issue') {
            if (
                result.status !== 201 ||
                result.body.mode !== payload.mode ||
                !/^logos_ai_[0-9a-f]{64}$/.test(result.body.token || '')
            )
                throw Error();
            // Return material remains in this component only. No sessionStorage,
            // localStorage, URL, log, telemetry or external request.
            const { token: key, ...item } = result.body;
            items.value = [item, ...items.value];
            secret.value = key;
            notice.value = 'Разрешение выдано. Ключ доступен однократно.';
        } else {
            if (!result.body.revoked || result.body.id !== target || 'token' in result.body)
                throw Error();
            items.value = items.value.map(i => (i.id === result.body.id ? result.body : i));
            notice.value = 'Разрешение отозвано.';
        }
    } catch {
        if (current(token)) {
            unknown.value = true;
            error.value =
                'Ответ потерян. Обновите список разрешений, не выдавайте новый ключ вслепую.';
            forget();
        }
    } finally {
        if (current(token)) busy.value = false;
    }
}
function issue() {
    if (!confirmed.value || unknown.value || secret.value) return;
    return mutate(path, { mode: mode.value, hours: hours.value, confirm: true }, 'issue');
}
async function revoke(item) {
    if (!window.confirm('Отозвать это подключение? Помощник потеряет доступ.')) return;
    // Pass the target separately: the server accepts only explicit confirmation.
    return mutate(path + '/' + item.id + '/revoke', { confirm: true }, 'revoke', item.id);
}
async function useSecret(copying) {
    if (!secret.value || busy.value) return;
    const token = begin();
    busy.value = true;
    try {
        if (!(await checkActor(token)) || !current(token)) return;
        if (copying) {
            await navigator.clipboard.writeText(secret.value);
            if (current(token)) {
                forget();
                notice.value = 'Ключ скопирован. Вставьте в защищённое хранилище секретов.';
            }
        } else revealed.value = true;
    } catch {
        if (current(token))
            error.value =
                'Не удалось скопировать ключ. Можно показать его после повторной проверки.';
    } finally {
        if (current(token)) busy.value = false;
    }
}
const reveal = () => useSecret(false),
    copy = () => useSecret(true);
function visibility() {
    if (document.visibilityState === 'hidden' && opened.value) {
        // Retire the entire owner-bound view on tab switch. Any committed but
        // unseen issue is found in the next explicit list; never retain key.
        reset();
        opened.value = false;
    }
}
onMounted(() => document.addEventListener('visibilitychange', visibility));
onBeforeUnmount(() => {
    document.removeEventListener('visibilitychange', visibility);
    reset();
});
</script>
<style scoped>
.integration-grants {
    display: grid;
    gap: 8px;
    margin-block: 8px;
    min-width: 0;
}
.integration-grants > button {
    justify-self: start;
}
.integration-grants__panel,
.integration-grants__fields,
.integration-grants__secret {
    display: grid;
    gap: 8px;
    min-width: 0;
}
.integration-grants h3,
.integration-grants h4,
.integration-grants p {
    margin: 0;
}
.integration-grants__fields,
.integration-grants__secret {
    border: 1px solid var(--editor-border);
    border-radius: 8px;
    padding: 12px;
}
.integration-grants__confirm {
    display: flex;
    align-items: flex-start;
    gap: 8px;
}
.integration-grants__actions,
.integration-grants__list li {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
    justify-content: space-between;
}
.integration-grants__list {
    display: grid;
    gap: 8px;
    list-style: none;
    padding: 0;
    margin: 0;
}
.integration-grants__list li {
    border-bottom: 1px solid var(--editor-border);
    padding-block: 8px;
}
.integration-grants button {
    min-height: 44px;
    white-space: normal;
}
</style>
