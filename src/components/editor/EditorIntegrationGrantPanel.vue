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
                    <legend>
                        {{
                            pending
                                ? 'Прежняя попытка (параметры зафиксированы)'
                                : 'Новое разрешение'
                        }}
                    </legend>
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
                <section v-if="pending" aria-label="Параметры прежней попытки">
                    <p>
                        <strong>Зафиксированное разрешение:</strong>
                        {{
                            pending.mode === 'drafts'
                                ? 'Чтение и сохранение своих черновиков'
                                : 'Чтение своих черновиков и рубрик'
                        }}
                        ·
                        {{
                            pending.hours === 1
                                ? '1 час'
                                : pending.hours === 4
                                ? '4 часа'
                                : '24 часа'
                        }}
                    </p>
                    <p>
                        Действует до
                        <time :datetime="pending.expires_at"
                            >{{ formatDate(pending.expires_at) }} ({{
                                pending.expires_at
                            }}
                            UTC)</time
                        >. Повтор не меняет права или срок.
                    </p>
                </section>
                <p v-if="unknown && !retryReady && !lostGrant" role="status">
                    Сначала обновите список. Если разрешение создано, но ключ не получен, отзовите
                    его перед повторной выдачей.
                </p>
                <button
                    v-if="retryReady"
                    type="button"
                    class="button button--outline"
                    :disabled="busy"
                    @click="retryIssue"
                >
                    Повторить ту же выдачу
                </button>
                <section
                    v-if="secret"
                    class="integration-grants__secret"
                    aria-label="Одноразовый ключ"
                >
                    <h4>Ключ доступен только сейчас</h4>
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
    unknown = ref(false),
    retryReady = ref(false),
    lostGrant = ref(null);
const items = ref([]),
    mode = ref('read'),
    hours = ref(1),
    confirmed = ref(false),
    secret = ref(''),
    revealed = ref(false),
    error = ref(''),
    notice = ref(''),
    pending = ref(null);
const path = '/api/editor/integrations/sites-grants';
const uidPattern = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;
const uuid4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
const storageKey = actor => `logos.sites-grant.issue.v1.${actor}`;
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
    retryReady.value = false;
    lostGrant.value = null;
    pending.value = null;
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
    pending.value = null;
    retryReady.value = false;
    lostGrant.value = null;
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
function iso(value) {
    try {
        return typeof value === 'string' && new Date(value).toISOString() === value;
    } catch {
        return false;
    }
}
function valid(item) {
    return (
        item &&
        uidPattern.test(item.id) &&
        item.client === 'sites-personal' &&
        uuid4.test(item.request_id || '') &&
        ['read', 'drafts'].includes(item.mode) &&
        [1, 4, 24].includes(item.hours) &&
        typeof item.revoked === 'boolean' &&
        typeof item.expired === 'boolean' &&
        iso(item.expires_at) &&
        iso(item.created_at) &&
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
        body.items.some(i => 'token' in i || 'receipt' in i) ||
        new Set(body.items.map(i => i.request_id)).size !== body.items.length ||
        !iso(body.server_time)
    )
        throw Error();
    return body;
}
function validAttempt(value) {
    return (
        value &&
        Object.keys(value).length === 5 &&
        uuid4.test(value.request_id || '') &&
        ['read', 'drafts'].includes(value.mode) &&
        [1, 4, 24].includes(value.hours) &&
        iso(value.expires_at) &&
        value.confirm === true
    );
}
function sameAttempt(item, packet) {
    return (
        item.request_id === packet.request_id &&
        item.mode === packet.mode &&
        item.hours === packet.hours &&
        item.expires_at === packet.expires_at
    );
}
function readPointer() {
    const raw = localStorage.getItem(storageKey(owner));
    if (raw === null) return null;
    const value = JSON.parse(raw);
    if (!validAttempt(value)) throw Error();
    return value;
}
function restoreAttempt(packet) {
    pending.value = packet;
    mode.value = packet.mode;
    hours.value = packet.hours;
    confirmed.value = false;
}
function remember(packet) {
    // Persist only the frozen request UUID/scopes/expiry, never the token.
    // Fail closed if recovery metadata cannot be saved before a POST.
    const existing = readPointer();
    if (existing && !sameAttempt(existing, packet)) {
        if (!pending.value) restoreAttempt(existing);
        unknown.value = true;
        retryReady.value = false;
        throw Error();
    }
    localStorage.setItem(storageKey(owner), JSON.stringify(packet));
    const checked = readPointer();
    if (!checked || !sameAttempt(checked, packet)) throw Error();
    restoreAttempt(packet);
}
function clearPointer() {
    const packet = pending.value;
    if (packet) {
        const saved = readPointer();
        if (saved && sameAttempt(saved, packet)) localStorage.removeItem(storageKey(owner));
    }
    pending.value = null;
    unknown.value = false;
    retryReady.value = false;
    lostGrant.value = null;
}
function markUnknown(
    message = 'Ответ потерян. Обновите список разрешений, не выдавайте новый ключ вслепую.'
) {
    unknown.value = true;
    retryReady.value = false;
    error.value = message;
    forget();
}
function reconcile(body) {
    items.value = body.items;
    available.value = true;
    retryReady.value = false;
    lostGrant.value = null;
    // A verified, scoped list can recover the pointer across tabs. It cannot
    // establish absence of a still in-flight request, so retry the same UUID.
    let stored;
    try {
        stored = readPointer();
    } catch {
        // A storage failure must block a new key, never the owner's ability
        // to see and revoke an already-issued grant.
        unknown.value = true;
        error.value =
            'Не удалось прочитать указатель. Выдача недоступна, существующие разрешения можно отозвать.';
        return;
    }
    if (stored && !pending.value) restoreAttempt(stored);
    if (!pending.value) {
        unknown.value = false;
        return;
    }
    const original = pending.value;
    restoreAttempt(original);
    const found = items.value.find(i => i.request_id === original.request_id);
    if (found) {
        if (found.revoked || found.expired) {
            try {
                clearPointer();
            } catch {
                unknown.value = true;
                error.value = 'Разрешение больше не действует, но указатель не удалось очистить.';
                return;
            }
            notice.value = 'Прежнее разрешение больше не действует. Можно выдать новое.';
            return;
        }
        lostGrant.value = found.id;
        unknown.value = true;
        notice.value = sameAttempt(found, original)
            ? 'Разрешение уже создано; ключ не восстанавливается. Отзовите его перед новой выдачей.'
            : 'Состояние попытки отличается. Отзовите найденное разрешение перед новой выдачей.';
        return;
    }
    // The issuance window is five minutes from the original server clock.
    // The server list serializes with grant issuance; after this cutoff an
    // absent, delayed exact request can no longer create an active grant.
    if (
        Date.parse(body.server_time) >
        Date.parse(original.expires_at) - original.hours * 3600000 + 300000
    ) {
        try {
            clearPointer();
        } catch {
            unknown.value = true;
            error.value = 'Срок попытки истёк, но указатель не удалось очистить.';
            return;
        }
        notice.value = 'Срок прежней попытки истёк. Можно явно выдать новое разрешение.';
        return;
    }
    unknown.value = true;
    retryReady.value = true;
    notice.value = 'Разрешение не найдено. Можно безопасно повторить только эту же попытку.';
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
        reconcile(next);
    } catch {
        if (current(token)) {
            available.value = false;
            retryReady.value = false;
            error.value =
                'Не удалось подтвердить разрешения или сохранить указатель. Повторите проверку.';
        }
    } finally {
        if (current(token)) loading.value = false;
    }
}
async function submitIssue(retry = false) {
    if (busy.value || loading.value || !available.value || retired.value || secret.value) return;
    if (
        retry
            ? !pending.value || !retryReady.value
            : !confirmed.value || unknown.value || pending.value
    )
        return;
    const token = begin(),
        selectedMode = mode.value,
        selectedHours = hours.value;
    busy.value = true;
    error.value = '';
    notice.value = '';
    confirmed.value = false;
    retryReady.value = false;
    try {
        if (!(await checkActor(token))) return;
        if (!retry) {
            // Fresh server clock and owner list before freezing an absolute
            // expiry. This also discovers unresolved pointer from another tab.
            const fresh = await request(path, token);
            if (!current(token) || fresh.status !== 200) throw Error();
            const list = safeList(fresh.body);
            if (!(await checkActor(token)) || !current(token)) return;
            reconcile(list);
            if (pending.value || unknown.value) return;
            const packet = {
                request_id: crypto.randomUUID(),
                mode: selectedMode,
                hours: selectedHours,
                expires_at: new Date(
                    Date.parse(list.server_time) + selectedHours * 3600000
                ).toISOString(),
                confirm: true
            };
            try {
                remember(packet);
            } catch {
                if (current(token)) {
                    unknown.value = true;
                    error.value =
                        'Не удалось сохранить идентификатор попытки. Разрешение не отправлено. Обновите список.';
                }
                return;
            }
        } else {
            // The trustworthy prior list permitted retry; still never replace
            // its immutable payload or submit under a different owner.
            remember(pending.value);
        }
        const packet = pending.value;
        if (!packet || !(await checkActor(token)) || !current(token)) return;
        unknown.value = true;
        const result = await request(path, token, 'POST', packet);
        if (!current(token)) return;
        if (![200, 201].includes(result.status)) {
            markUnknown(
                'Операция не подтверждена. Обновите список разрешений, не выдавайте новый ключ вслепую.'
            );
            return;
        }
        if (!(await checkActor(token)) || !current(token)) return;
        if (!valid(result.body) || !sameAttempt(result.body, packet)) throw Error();
        if (
            result.status === 201 &&
            result.body.receipt === 'created' &&
            /^logos_ai_[0-9a-f]{64}$/.test(result.body.token || '')
        ) {
            const key = result.body.token;
            const item = { ...result.body };
            delete item.token;
            delete item.receipt;
            if (item.revoked || item.expired) throw Error();
            // Secret is displayed only for the first valid 201 response. A
            // metadata-only existing receipt never returns or reveals a key.
            clearPointer();
            items.value = [item, ...items.value.filter(i => i.id !== item.id)];
            secret.value = key;
            notice.value = 'Разрешение выдано. Ключ доступен однократно.';
        } else if (
            result.status === 200 &&
            result.body.receipt === 'existing' &&
            !('token' in result.body)
        ) {
            const item = { ...result.body };
            delete item.receipt;
            items.value = [item, ...items.value.filter(i => i.id !== item.id)];
            if (item.revoked || item.expired) {
                clearPointer();
                notice.value = 'Прежнее разрешение больше не действует.';
            } else {
                lostGrant.value = item.id;
                unknown.value = true;
                notice.value =
                    'Разрешение уже создано; ключ не восстанавливается. Отзовите его перед новой выдачей.';
            }
        } else throw Error();
    } catch {
        if (current(token)) markUnknown();
    } finally {
        if (current(token)) busy.value = false;
    }
}
function issue() {
    return submitIssue(false);
}
function retryIssue() {
    return submitIssue(true);
}
async function revoke(item) {
    if (
        busy.value ||
        loading.value ||
        !available.value ||
        retired.value ||
        secret.value ||
        !window.confirm('Отозвать это подключение? Помощник потеряет доступ.')
    )
        return;
    const token = begin();
    busy.value = true;
    error.value = '';
    notice.value = '';
    confirmed.value = false;
    try {
        if (!(await checkActor(token))) return;
        const result = await request(path + '/' + item.id + '/revoke', token, 'POST', {
            confirm: true
        });
        if (!current(token)) return;
        if (
            result.status !== 200 ||
            !valid(result.body) ||
            !result.body.revoked ||
            result.body.id !== item.id ||
            'token' in result.body
        ) {
            markUnknown('Отзыв не подтверждён. Обновите список разрешений.');
            return;
        }
        if (!(await checkActor(token)) || !current(token)) return;
        items.value = items.value.map(i => (i.id === result.body.id ? result.body : i));
        if (pending.value && result.body.request_id === pending.value.request_id) {
            try {
                clearPointer();
            } catch {
                unknown.value = true;
                error.value =
                    'Разрешение отозвано, но указатель не удалось очистить. Обновите список.';
            }
        }
        notice.value = 'Разрешение отозвано.';
    } catch {
        if (current(token)) markUnknown('Отзыв не подтверждён. Обновите список разрешений.');
    } finally {
        if (current(token)) busy.value = false;
    }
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
