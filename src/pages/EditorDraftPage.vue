<template>
    <main class="container draft-workspace">
        <header class="draft-heading">
            <div>
                <p class="draft-label">Логос · Редакция</p>
                <h1>Черновик материала</h1>
            </div>
            <button
                v-if="authorized"
                class="button button--outline"
                type="button"
                :disabled="busy || mayLoseDraft"
                @click="logout"
            >
                Выйти
            </button>
        </header>

        <AsyncState
            v-if="blocked"
            type="error"
            title="Редактор недоступен"
            message="Проверьте адрес черновика и подключение HTTPS."
        />
        <form v-else-if="needsLogin" class="draft-panel draft-login" @submit.prevent="login">
            <h2>Вход в редакцию</h2>
            <p>Введите выданный ключ редактора. Он не сохраняется в браузере.</p>
            <label for="editor-key">Ключ редактора</label>
            <input
                id="editor-key"
                ref="keyInput"
                v-model="key"
                type="password"
                required
                autocomplete="off"
            />
            <button class="button button--primary" :disabled="busy" type="submit">
                {{ busy ? 'Входим…' : 'Войти' }}
            </button>
        </form>

        <LoadingSkeleton
            v-if="busy && !needsLogin && !draft"
            variant="article"
            label="Открываем черновик…"
        />
        <AsyncState v-if="error" type="error" title="Операция не завершена" :message="error" />
        <button
            v-if="!busy && !draft && !blocked && !needsLogin && error"
            class="button button--outline"
            type="button"
            @click="refresh"
        >
            Повторить открытие
        </button>

        <form v-if="draft" class="draft-grid" @submit.prevent="save">
            <section class="draft-panel draft-fields" aria-label="Содержимое черновика">
                <label for="editor-title">Заголовок</label>
                <input
                    id="editor-title"
                    v-model="title"
                    type="text"
                    required
                    maxlength="255"
                    :readonly="publishing || publishedVersion !== null"
                />
                <label for="editor-body">Текст</label>
                <textarea
                    id="editor-body"
                    v-model="content"
                    rows="14"
                    :readonly="publishing || publishedVersion !== null"
                ></textarea>
            </section>
            <aside class="draft-panel draft-actions">
                <p class="draft-label">Статус</p>
                <p role="status" aria-live="polite">{{ status }}</p>
                <p v-if="publishedVersion === null" class="muted">
                    Черновик сохраняется после паузы в наборе. Сохранение не публикует материал.
                </p>
                <button
                    class="button button--primary"
                    v-if="publishedVersion === null"
                    type="submit"
                    :disabled="busy || !canSave"
                >
                    {{ saving ? 'Сохраняем…' : 'Сохранить черновик' }}
                </button>
                <button
                    v-if="publishedVersion === null"
                    class="button button--outline"
                    type="button"
                    :disabled="!canPublish"
                    @click="publish"
                >
                    {{ publishing ? 'Публикуем…' : 'Опубликовать' }}
                </button>
                <button
                    v-if="publicationUnknown && authorized"
                    class="button button--outline"
                    type="button"
                    :disabled="busy"
                    @click="refresh"
                >
                    Проверить состояние черновика
                </button>
                <template v-if="conflict !== null">
                    <p role="alert">
                        На сервере версия {{ conflict }}.
                        <span v-if="dirty">Ваши правки остались в форме.</span>
                    </p>
                    <button
                        class="button button--outline"
                        type="button"
                        :disabled="busy || !authorized"
                        @click="compare"
                    >
                        Посмотреть версию сервера
                    </button>
                    <details v-if="serverDraft" open>
                        <summary>Версия {{ serverDraft.version }} на сервере</summary>
                        <strong>{{ serverDraft.title }}</strong>
                        <pre>{{ serverDraft.content }}</pre>
                        <button
                            class="button button--outline"
                            type="button"
                            :disabled="busy"
                            @click="useServer"
                        >
                            {{ dirty ? 'Отбросить мои правки' : 'Принять версию сервера' }}
                        </button>
                    </details>
                </template>
            </aside>
        </form>
    </main>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { onBeforeRouteLeave, onBeforeRouteUpdate } from 'vue-router';
import AsyncState from '@/components/ui/AsyncState.vue';
import LoadingSkeleton from '@/components/ui/LoadingSkeleton.vue';

const props = defineProps({ uid: { type: String, required: true } });
const uidValid = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(props.uid);
const blocked = !uidValid || window.location.protocol !== 'https:';
const draftPath = '/api/editor/drafts/' + encodeURIComponent(props.uid);
const sessionPath = '/api/editor/session';
const key = ref('');
const keyInput = ref(null);
const title = ref('');
const content = ref('');
const draft = ref(null);
const serverDraft = ref(null);
const conflict = ref(null);
const busy = ref(false);
const saving = ref(false);
const autosavePaused = ref(false);
const publishing = ref(false);
const publishedVersion = ref(null);
const publicationUnknown = ref(false);
const needsLogin = ref(false);
const authorized = ref(false);
const error = ref('');
const exitWarning = 'Есть несохранённые изменения. Покинуть редактор?';
const requests = new AbortController();
const dirty = computed(
    () =>
        draft.value !== null &&
        (title.value !== draft.value.title || content.value !== draft.value.content)
);
const mayLoseDraft = computed(() => dirty.value || saving.value);
const canSave = computed(
    () =>
        authorized.value &&
        dirty.value &&
        !!title.value.trim() &&
        conflict.value === null &&
        publishedVersion.value === null &&
        !publicationUnknown.value
);
const canAutosave = computed(() => canSave.value && !busy.value && !autosavePaused.value);
const canPublish = computed(
    () =>
        authorized.value &&
        !busy.value &&
        draft.value !== null &&
        !dirty.value &&
        conflict.value === null &&
        publishedVersion.value === null &&
        !publicationUnknown.value
);
const status = computed(() => {
    if (publishedVersion.value !== null)
        return 'Материал опубликован · версия ' + publishedVersion.value;
    if (publicationUnknown.value) return 'Результат публикации пока не подтверждён';
    if (saving.value) return 'Сохраняем черновик…';
    if (dirty.value && autosavePaused.value) return 'Автосохранение приостановлено';
    return dirty.value
        ? 'Есть несохранённые изменения'
        : 'Черновик сохранён · версия ' + draft.value?.version;
});

async function request(path, method = 'GET', payload) {
    const response = await fetch(path, {
        method,
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        signal: requests.signal,
        headers: payload ? { 'Content-Type': 'application/json' } : {},
        body: payload ? JSON.stringify(payload) : undefined
    });
    let body;
    if (response.status === 200 || response.status === 409) body = await response.json();
    return { status: response.status, body };
}

function accept(result) {
    draft.value = result;
    title.value = result.title;
    content.value = result.content;
    conflict.value = null;
    serverDraft.value = null;
    autosavePaused.value = false;
}

function readResult(result) {
    const item = result.body;
    if (
        item?.publication_id !== props.uid.toLowerCase() ||
        !Number.isInteger(item.version) ||
        item.version < 0 ||
        typeof item.title !== 'string' ||
        typeof item.content !== 'string'
    ) {
        throw new Error('Сервер не вернул черновик.');
    }
    return item;
}

async function askForKey() {
    needsLogin.value = true;
    authorized.value = false;
    await nextTick();
    keyInput.value?.focus();
}

async function execute(action) {
    if (busy.value || blocked) return;
    busy.value = true;
    error.value = '';
    try {
        await action();
    } catch (failure) {
        if (!requests.signal.aborted) error.value = failure?.message || 'Повторите попытку.';
    } finally {
        busy.value = false;
    }
}

async function openDraft() {
    const result = await request(draftPath);
    if (result.status === 401) return askForKey();
    if (result.status !== 200) {
        throw new Error(
            result.status === 404 ? 'Черновик не найден.' : 'Не удалось открыть черновик.'
        );
    }
    const current = readResult(result);
    publicationUnknown.value = false;
    needsLogin.value = false;
    authorized.value = true;
    if (!dirty.value) accept(current);
    else if (current.version !== draft.value.version) {
        conflict.value = current.version;
        serverDraft.value = current;
    }
}

const refresh = () => execute(openDraft);
const login = () =>
    execute(async () => {
        const access_key = key.value.trim();
        key.value = '';
        const result = await request(sessionPath, 'POST', { access_key });
        if (result.status !== 204) {
            throw new Error(
                result.status === 401
                    ? 'Ключ редактора недействителен.'
                    : result.status === 429
                    ? 'Слишком много попыток. Попробуйте позже.'
                    : 'Не удалось войти в редакцию.'
            );
        }
        needsLogin.value = false;
        authorized.value = true;
        await openDraft();
    });

const save = () =>
    execute(async () => {
        if (!canSave.value) return;
        const submitted = {
            expected_version: draft.value.version,
            title: title.value,
            content: content.value
        };
        saving.value = true;
        try {
            const result = await request(draftPath, 'PUT', submitted);
            if (result.status === 401) {
                await askForKey();
                throw new Error('Сессия истекла. Войдите снова: правки остались в форме.');
            }
            if (result.status === 409 && Number.isInteger(result.body?.current_version)) {
                conflict.value = result.body.current_version;
                return;
            }
            if (result.status !== 200) {
                throw new Error(
                    'Черновик не сохранён. Проверьте заголовок и объём текста, затем повторите.'
                );
            }
            const current = readResult(result);
            // Не теряем текст, введённый в процессе сохранения.
            const titleUnchanged = title.value === submitted.title;
            const textUnchanged = content.value === submitted.content;
            draft.value = current;
            if (titleUnchanged) title.value = current.title;
            if (textUnchanged) content.value = current.content;
            autosavePaused.value = false;
        } catch (failure) {
            autosavePaused.value = true;
            if (failure instanceof TypeError)
                throw new Error('Нет подтверждения сохранения. Правки остались в форме.');
            throw failure;
        } finally {
            saving.value = false;
        }
    });

watch([title, content, canAutosave], (_values, _previous, onCleanup) => {
    if (!canAutosave.value) return;
    const timeout = window.setTimeout(() => {
        if (canAutosave.value) save();
    }, 1400);
    onCleanup(() => window.clearTimeout(timeout));
});

function publish() {
    if (!canPublish.value) return;
    const version = draft.value.version;
    if (
        !window.confirm(
            'Опубликовать сохранённую версию ' + version + '? Материал станет публичным.'
        )
    )
        return;
    return execute(async () => {
        publishing.value = true;
        publicationUnknown.value = true;
        try {
            const result = await request(draftPath + '/publish', 'POST', {
                expected_version: version
            });
            if (result.status === 401) {
                publicationUnknown.value = false;
                await askForKey();
                throw new Error('Сессия истекла. Войдите снова перед публикацией.');
            }
            if (result.status === 409 && Number.isInteger(result.body?.current_version)) {
                publicationUnknown.value = false;
                conflict.value = result.body.current_version;
                return;
            }
            if (
                result.status !== 200 ||
                result.body?.publication_id !== props.uid.toLowerCase() ||
                result.body?.version !== version
            )
                throw new Error('Исход публикации не подтверждён. Проверьте состояние черновика.');
            publishedVersion.value = version;
            publicationUnknown.value = false;
        } finally {
            publishing.value = false;
        }
    });
}

const compare = () =>
    execute(async () => {
        const result = await request(draftPath);
        if (result.status === 401) return askForKey();
        if (result.status !== 200) throw new Error('Не удалось получить серверную версию.');
        serverDraft.value = readResult(result);
        conflict.value = serverDraft.value.version;
    });

function useServer() {
    if (serverDraft.value && (!dirty.value || window.confirm('Отбросить несохранённые изменения?')))
        accept(serverDraft.value);
}

const logout = () =>
    execute(async () => {
        if (dirty.value) return;
        const result = await request(sessionPath, 'DELETE');
        if (result.status !== 204) throw new Error('Не удалось завершить сеанс.');
        draft.value = null;
        publishedVersion.value = null;
        publicationUnknown.value = false;
        title.value = '';
        content.value = '';
        serverDraft.value = null;
        conflict.value = null;
        await askForKey();
    });

function beforeUnload(event) {
    if (mayLoseDraft.value || publishing.value) {
        event.preventDefault();
        event.returnValue = '';
    }
}

const robots = document.createElement('meta');
robots.name = 'robots';
robots.content = 'noindex, nofollow';
onMounted(() => {
    document.title = 'Черновик · Логос';
    document.head.appendChild(robots);
    window.addEventListener('beforeunload', beforeUnload);
    refresh();
});
onBeforeRouteLeave(() => !publishing.value && (!mayLoseDraft.value || window.confirm(exitWarning)));
onBeforeRouteUpdate(
    (to, from) =>
        to.path === from.path ||
        (!publishing.value && (!mayLoseDraft.value || window.confirm(exitWarning)))
);
onBeforeUnmount(() => {
    requests.abort();
    window.removeEventListener('beforeunload', beforeUnload);
    robots.remove();
});
</script>

<style scoped>
.draft-workspace {
    padding-block: clamp(24px, 5vw, 66px);
}
.draft-heading {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 12px;
    margin-bottom: 20px;
}
.draft-heading h1 {
    margin: 0;
    font-size: clamp(27px, 5vw, 42px);
}
.draft-label {
    color: var(--color-accent-dark);
    font-size: 13px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
}
.draft-grid {
    display: grid;
    grid-template-columns: minmax(0, 3fr) minmax(0, 1fr);
    gap: 18px;
}
.draft-panel {
    display: grid;
    min-width: 0;
    align-content: start;
    gap: 10px;
    border: 1px solid var(--color-border);
    border-radius: 20px;
    background: var(--color-surface);
    padding: clamp(14px, 3vw, 24px);
}
.draft-panel p {
    margin: 0;
}
.draft-panel input,
.draft-panel textarea {
    width: 100%;
    max-width: 100%;
    border: 1px solid var(--color-border);
    border-radius: 10px;
    padding: 10px;
    font: inherit;
    color: inherit;
    background: var(--color-surface-muted);
}
.draft-panel textarea {
    min-height: 240px;
    resize: vertical;
}
.draft-panel label {
    font-weight: 700;
}
.draft-panel pre {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    max-height: 230px;
    overflow: auto;
}
.draft-panel button:disabled,
.draft-heading button:disabled {
    opacity: 0.65;
    cursor: not-allowed;
}
.draft-login {
    max-width: 490px;
    margin-bottom: 18px;
}
.muted {
    color: var(--color-text-muted);
}
@media (max-width: 750px) {
    .draft-grid {
        grid-template-columns: minmax(0, 1fr);
    }
}
</style>
