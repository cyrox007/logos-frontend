<template>
    <section class="administration" :aria-label="section === 'users' ? 'Пользователи' : 'Журнал'">
        <h2>{{ section === 'users' ? 'Пользователи редакции' : 'Журнал управления доступом' }}</h2>
        <p v-if="error" role="alert">{{ error }}</p>
        <p v-if="notice" role="status">{{ notice }}</p>
        <p v-if="loading" role="status">Загружаем…</p>
        <template v-if="section === 'users'">
            <form class="editor-admin-form" @submit.prevent="create">
                <h3>Добавить сотрудника</h3>
                <label
                    ><input v-model="existing" type="checkbox" /> Существующий пользователь</label
                >
                <label v-if="existing"
                    >Идентификатор пользователя
                    <input v-model="form.existing_uid" required maxlength="36"
                /></label>
                <label v-else>Имя <input v-model="form.name" required maxlength="100" /></label>
                <label
                    >Логин <input v-model="form.login" required maxlength="64" autocomplete="off"
                /></label>
                <label
                    >Роль
                    <select v-model="form.role" aria-label="Роль нового сотрудника">
                        <option v-for="(label, value) in roles" :key="value" :value="value">
                            {{ label }}
                        </option>
                    </select></label
                >
                <label
                    >Начальный пароль
                    <input
                        v-model="form.password"
                        type="password"
                        minlength="12"
                        maxlength="128"
                        required
                        autocomplete="new-password"
                /></label>
                <button class="button button--primary" :disabled="loading">Добавить</button>
            </form>
            <p v-if="!rows.length && !loading && !error">Нет редакционных пользователей.</p>
            <article v-for="row in rows" :key="row.uid" class="editor-admin-row">
                <h3>{{ row.name || row.login || 'Пользователь редакции' }}</h3>
                <p>
                    {{ row.login || 'Логин не задан' }} ·
                    {{ row.role === 'admin' ? 'Администратор' : roles[row.role] }} ·
                    {{ row.blocked ? 'Заблокирован' : 'Активен' }}
                </p>
                <template v-if="row.role !== 'admin'">
                    <div class="editor-admin-actions">
                        <label
                            >Роль
                            <select
                                :value="row.role"
                                :aria-label="
                                    'Роль сотрудника ' + (row.name || row.login || row.uid)
                                "
                                :disabled="loading"
                                @change="changeRole(row, $event)"
                            >
                                <option v-for="(label, value) in roles" :key="value" :value="value">
                                    {{ label }}
                                </option>
                            </select></label
                        >
                        <button
                            class="button button--outline"
                            :disabled="loading"
                            @click="change(row, { action: 'block', blocked: !row.blocked })"
                        >
                            {{ row.blocked ? 'Разблокировать' : 'Заблокировать' }}
                        </button>
                        <button
                            class="button button--outline"
                            :disabled="loading"
                            @click="change(row, { action: 'revoke' })"
                        >
                            Завершить все сессии
                        </button>
                        <button
                            class="button button--outline"
                            :disabled="loading"
                            @click="openSessions(row)"
                        >
                            Активные сессии
                        </button>
                        <button
                            class="button button--outline"
                            :disabled="loading"
                            @click="openReset(row)"
                        >
                            Изменить данные
                        </button>
                    </div>
                    <form
                        v-if="selected === row.uid"
                        class="editor-admin-form"
                        @submit.prevent="reset(row)"
                    >
                        <label
                            >Логин
                            <input v-model="resetLogin" required maxlength="64" autocomplete="off"
                        /></label>
                        <label
                            >Новый пароль
                            <input
                                v-model="resetPassword"
                                type="password"
                                minlength="12"
                                maxlength="128"
                                required
                                autocomplete="new-password"
                        /></label>
                        <button class="button button--primary" :disabled="loading || row.blocked">
                            Установить пароль
                        </button>
                        <button
                            class="button button--outline"
                            type="button"
                            @click="
                                selected = '';
                                resetPassword = '';
                            "
                        >
                            Отмена
                        </button>
                        <label
                            >Имя редакционного сотрудника
                            <input v-model="resetName" maxlength="100"
                        /></label>
                        <button
                            class="button button--outline"
                            type="button"
                            :disabled="loading || !resetName.trim()"
                            @click="change(row, { action: 'name', name: resetName })"
                        >
                            Сохранить имя
                        </button>
                    </form>
                    <section v-if="sessionOwner === row.uid">
                        <h4>Активные сессии</h4>
                        <p v-if="!sessions.length && !loading">Нет активных сессий.</p>
                        <div
                            v-for="session in sessions"
                            :key="session.id"
                            class="editor-admin-actions"
                        >
                            <span>{{ new Date(session.created_at).toLocaleString('ru-RU') }}</span>
                            <button
                                class="button button--outline"
                                :disabled="loading"
                                @click="endSession(row, session)"
                            >
                                Завершить сессию
                            </button>
                        </div>
                    </section>
                </template>
            </article>
        </template>
        <template v-else>
            <p v-if="!rows.length && !loading && !error">Журнал пока пуст.</p>
            <article v-for="row in rows" :key="row.id" class="editor-admin-row">
                <strong>{{ auditLabel(row.action) }}</strong>
                <p>{{ new Date(row.created_at).toLocaleString('ru-RU') }}</p>
                <p>Исполнитель: {{ row.actor_uid }}</p>
                <p>Пользователь: {{ row.target_uid }}</p>
            </article>
        </template>
        <button v-if="next" class="button button--outline" :disabled="loading" @click="load(true)">
            Показать ещё
        </button>
        <button class="button button--outline" :disabled="loading" @click="load(false)">
            Обновить
        </button>
    </section>
</template>
<script setup>
import { ref, watch } from 'vue';
const props = defineProps({
    section: { type: String, required: true },
    request: { type: Function, required: true }
});
const emit = defineEmits(['session-expired']);
function auditLabel(action) {
    const labels = {
        bootstrap: 'Назначение первичного администратора',
        block: 'Блокировка',
        unblock: 'Разблокировка',
        password: 'Установка пароля',
        name: 'Изменение имени',
        revoke: 'Завершение всех сессий',
        revoke_session: 'Завершение сессии'
    };
    const [operation, role] = action.split(':');
    if (operation === 'create') return 'Создан пользователь: ' + (roles[role] || role);
    if (operation === 'role') return 'Изменена роль: ' + (roles[role] || role);
    return labels[action] || action;
}
const roles = {
    chief: 'Главный редактор',
    editor: 'Редактор',
    author: 'Автор',
    corrector: 'Корректор'
};
const rows = ref([]);
const next = ref(null);
const loading = ref(false);
const error = ref('');
const notice = ref('');
const existing = ref(false);
const form = ref({ name: '', existing_uid: '', login: '', role: 'editor', password: '' });
const selected = ref('');
const resetLogin = ref('');
const resetPassword = ref('');
const resetName = ref('');
const sessionOwner = ref('');
const sessions = ref([]);
let generation = 0;
async function operation(path, method = 'GET', payload) {
    const result = await props.request(path, method, payload);
    if (result.status === 401) emit('session-expired');
    if (result.status !== 200 || !result.body) {
        throw new Error(
            result.status === 403
                ? 'Недостаточно полномочий.'
                : result.status === 409
                ? 'Допуск или логин уже существует.'
                : 'Операция не подтверждена. Проверьте данные и обновите список.'
        );
    }
    return result.body;
}
async function load(more = false) {
    const own = ++generation;
    loading.value = true;
    error.value = '';
    if (!more) {
        rows.value = [];
        next.value = null;
    }
    try {
        const path =
            '/api/editor/' +
            props.section +
            (more && next.value ? '?before=' + encodeURIComponent(next.value) : '');
        const result = await operation(path);
        if (own !== generation) return;
        rows.value.push(...result.items);
        next.value = result.next;
    } catch (failure) {
        if (own === generation) error.value = failure.message;
    } finally {
        if (own === generation) loading.value = false;
    }
}
async function perform(path, method, payload) {
    loading.value = true;
    error.value = '';
    notice.value = '';
    try {
        await operation(path, method, payload);
        notice.value = 'Изменения сохранены.';
        return true;
    } catch (failure) {
        error.value = failure.message;
        return false;
    } finally {
        loading.value = false;
    }
}
async function create() {
    const f = form.value;
    const payload = {
        role: f.role,
        login: f.login,
        password: f.password,
        ...(existing.value ? { existing_uid: f.existing_uid } : { name: f.name })
    };
    f.password = '';
    if (await perform('/api/editor/users', 'POST', payload)) {
        f.name = f.existing_uid = f.login = '';
        await load();
    }
}
async function change(row, payload) {
    if (await perform('/api/editor/users/' + row.uid, 'POST', payload)) {
        await load();
        if (sessionOwner.value === row.uid) await openSessions(row);
    }
}
async function changeRole(row, event) {
    const value = event.target.value;
    event.target.value = row.role;
    if (value !== row.role) await change(row, { action: 'role', role: value });
}
function openReset(row) {
    selected.value = row.uid;
    resetLogin.value = row.login || '';
    resetPassword.value = '';
    resetName.value = row.name;
}
async function reset(row) {
    const password = resetPassword.value;
    resetPassword.value = '';
    await change(row, { action: 'password', login: resetLogin.value, password });
}
async function openSessions(row) {
    sessionOwner.value = row.uid;
    sessions.value = [];
    loading.value = true;
    try {
        const result = await operation('/api/editor/users/' + row.uid + '/sessions');
        if (sessionOwner.value === row.uid) sessions.value = result.items;
    } catch (failure) {
        error.value = failure.message;
    } finally {
        loading.value = false;
    }
}
async function endSession(row, session) {
    if (await perform('/api/editor/users/' + row.uid + '/sessions/' + session.id, 'DELETE'))
        await openSessions(row);
}
watch(
    () => props.section,
    () => {
        selected.value = sessionOwner.value = resetPassword.value = '';
        load();
    },
    { immediate: true }
);
</script>
<style scoped>
.administration {
    min-width: 0;
    overflow-wrap: anywhere;
}
.editor-admin-form,
.editor-admin-row {
    padding: 1rem 0;
    border-bottom: 1px solid currentColor;
}
.editor-admin-form {
    display: grid;
    gap: 0.75rem;
    max-width: 40rem;
}
.editor-admin-form label,
.editor-admin-actions label {
    display: grid;
    gap: 0.25rem;
}
.editor-admin-form input,
.editor-admin-form select,
.editor-admin-actions select {
    max-width: 100%;
    min-width: 0;
    min-height: 44px;
}
.editor-admin-actions {
    display: flex;
    flex-wrap: wrap;
    align-items: end;
    gap: 0.5rem;
}
.editor-admin-actions button,
.editor-admin-form button {
    min-height: 44px;
}
</style>
