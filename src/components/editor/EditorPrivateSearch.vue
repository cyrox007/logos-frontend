<template>
    <details class="private-search" @toggle="toggled">
        <summary>Поиск по мастерской</summary>
        <form @submit.prevent="run(0)">
            <label>Слова для поиска<input v-model="query" maxlength="160" @input="clear" /></label>
            <div class="private-search__filters">
                <label
                    >Материалы<select aria-label="Материалы" v-model="kind" @change="clear">
                        <option v-for="(name, key) in kinds" :key="key" :value="key">
                            {{ name }}
                        </option>
                    </select></label
                >
                <label
                    >Состояние<select aria-label="Состояние" v-model="scope" @change="clear">
                        <option value="active">Текущие</option>
                        <option value="archived">Архив</option>
                        <option value="trashed">Корзина заметок</option>
                        <option value="all">Текущие и архив</option>
                    </select></label
                >
                <label
                    >Сортировка<select aria-label="Сортировка" v-model="sort" @change="clear">
                        <option value="relevance">По совпадению</option>
                        <option value="title">По названию</option>
                    </select></label
                >
            </div>
            <button type="submit" class="button button--primary" :disabled="busy || !query.trim()">
                Найти
            </button>
        </form>
        <p>
            Только ваши текущие редакции исследований, заметок, личных источников, свидетельств и
            мыслей. История и публикации не включены.
        </p>
        <p v-if="busy" role="status">Проверяем доступ и ищем…</p>
        <p v-if="error" role="alert">{{ error }}</p>
        <p v-if="searched && !rows.length" role="status">Ничего не найдено.</p>
        <ul v-if="rows.length" aria-label="Результаты личного поиска">
            <li v-for="row in rows" :key="row.kind + ':' + row.id">
                <strong>{{ row.label }}</strong>
                <span
                    >{{ kinds[row.kind] }} · редакция {{ row.version }} ·
                    {{ statusLabels[row.state] }}</span
                >
                <p>{{ row.snippet }}</p>
                <button type="button" class="button button--outline" @click="open(row)">
                    Открыть
                </button>
            </li>
        </ul>
        <div v-if="searched" class="private-search__filters">
            <button
                v-if="offset"
                type="button"
                class="button button--outline"
                :disabled="busy"
                @click="run(offset - 20)"
            >
                Предыдущая страница
            </button>
            <button
                v-if="next !== null"
                type="button"
                class="button button--outline"
                :disabled="busy"
                @click="run(next)"
            >
                Следующая страница
            </button>
        </div>
        <p v-if="limited">Уточните запрос: показаны первые 420 совпадений.</p>
    </details>
</template>
<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue';
import { useRouter } from 'vue-router';
import { canonicalUUID, snapshotVersion } from '@/domain/editor-private-snapshot.mjs';
const props = defineProps({
    actor: { type: String, required: true },
    role: { type: String, required: true },
    permissions: { type: Array, required: true }
});
const emit = defineEmits(['session-expired']);
const router = useRouter();
const kinds = {
    all: 'Все материалы',
    research: 'Исследование',
    note: 'Заметка',
    source: 'Личный источник',
    witness: 'Свидетельство',
    claim: 'Мысль'
};
const statusLabels = {
    idea: 'Замысел',
    collecting: 'Сбор материалов',
    researching: 'Исследование',
    structuring: 'Структура',
    writing: 'Написание',
    proofreading: 'Вычитка',
    source_checking: 'Проверка источников',
    completed: 'Завершено',
    deferred: 'Отложено',
    archived: 'Архив',
    active: 'Текущая',
    trashed: 'Корзина',
    open: 'Открыто',
    in_progress: 'В работе'
};
const query = ref(''),
    kind = ref('all'),
    scope = ref('active'),
    sort = ref('relevance'),
    rows = ref([]),
    busy = ref(false),
    searched = ref(false),
    error = ref(''),
    offset = ref(0),
    next = ref(null),
    limited = ref(false);
let generation = 0,
    controller = null,
    alive = true;
function clear() {
    generation++;
    controller?.abort();
    controller = null;
    rows.value = [];
    searched.value = false;
    busy.value = false;
    next.value = null;
    limited.value = false;
    error.value = '';
}
function toggled(e) {
    if (!e.target.open) clear();
}
function own(token) {
    if (!alive || token !== generation) throw Error();
}
async function verify(token, signal) {
    const response = await fetch('/api/editor/me', {
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        signal
    });
    const me = await response.json().catch(() => null);
    own(token);
    if (
        response.status === 401 ||
        (response.ok &&
            (me?.uid !== props.actor ||
                me.role !== props.role ||
                !Array.isArray(me.permissions) ||
                JSON.stringify([...me.permissions].sort()) !==
                    JSON.stringify([...props.permissions].sort())))
    ) {
        conceal();
        emit('session-expired');
        throw Error();
    }
    if (!response.ok || !me?.permissions.includes('read')) throw Error();
}
function valid(row) {
    return (
        row &&
        Object.prototype.hasOwnProperty.call(kinds, row.kind) &&
        row.kind !== 'all' &&
        canonicalUUID(row.id) &&
        snapshotVersion(row.version) &&
        Object.prototype.hasOwnProperty.call(statusLabels, row.state) &&
        typeof row.label === 'string' &&
        row.label.length <= 2000 &&
        typeof row.snippet === 'string' &&
        row.snippet.length <= 1400 &&
        (['research', 'claim', 'witness'].includes(row.kind)
            ? canonicalUUID(row.research_id)
            : row.research_id === null) &&
        (row.kind !== 'research' || row.id === row.research_id)
    );
}
async function run(page) {
    clear();
    const token = generation;
    controller = new AbortController();
    const { signal } = controller;
    busy.value = true;
    try {
        await verify(token, signal);
        const body = {
            query: query.value,
            kind: kind.value,
            scope: scope.value,
            sort: sort.value,
            offset: page
        };
        const response = await fetch('/api/editor/research-search', {
            method: 'POST',
            credentials: 'same-origin',
            cache: 'no-store',
            redirect: 'error',
            signal,
            headers: { 'Content-Type': 'application/json', 'X-Logos-Research-Actor': props.actor },
            body: JSON.stringify(body)
        });
        const payload = await response.json().catch(() => null);
        own(token);
        if (response.status === 401 || payload?.code === 'research_actor_mismatch') {
            conceal();
            emit('session-expired');
            return;
        }
        if (!response.ok) throw Error();
        if (
            !Array.isArray(payload?.items) ||
            payload.items.length > 20 ||
            !payload.items.every(valid) ||
            !(
                payload.next_offset === null ||
                (Number.isInteger(payload.next_offset) &&
                    payload.next_offset === page + 20 &&
                    payload.next_offset <= 400)
            ) ||
            typeof payload.limited !== 'boolean'
        )
            throw Error();
        await verify(token, signal);
        own(token);
        rows.value = payload.items;
        offset.value = page;
        next.value = payload.next_offset;
        limited.value = payload.limited;
        searched.value = true;
    } catch {
        if (alive && token === generation)
            error.value = 'Не удалось подтвердить результаты. Повторите поиск.';
    } finally {
        if (alive && token === generation) busy.value = false;
    }
}
async function open(row) {
    if (!rows.value.includes(row)) return;
    clear();
    const token = generation;
    controller = new AbortController();
    busy.value = true;
    try {
        await verify(token, controller.signal);
        own(token);
        const destination =
            row.kind === 'note'
                ? { section: 'notes', note: row.id, note_status: row.state }
                : row.kind === 'source'
                ? { section: 'sources', source: row.id }
                : {
                      section: 'research',
                      research: row.research_id,
                      pane:
                          row.kind === 'claim'
                              ? 'claims'
                              : row.kind === 'witness'
                              ? 'sources'
                              : 'overview',
                      ...(row.kind === 'claim'
                          ? { claim: row.id }
                          : row.kind === 'witness'
                          ? { witness: row.id }
                          : {})
                  };
        await router.push({ name: 'editor-drafts', query: destination });
    } catch {
        if (alive && token === generation) error.value = 'Не удалось подтвердить доступ к записи.';
    } finally {
        if (alive && token === generation) busy.value = false;
    }
}
function conceal() {
    clear();
    query.value = '';
}
function hidden() {
    if (document.visibilityState !== 'visible') conceal();
}
onMounted(() => {
    window.addEventListener('blur', conceal);
    window.addEventListener('pageshow', conceal);
    document.addEventListener('visibilitychange', hidden);
});
onBeforeUnmount(() => {
    alive = false;
    clear();
    window.removeEventListener('blur', conceal);
    window.removeEventListener('pageshow', conceal);
    document.removeEventListener('visibilitychange', hidden);
});
</script>
<style scoped>
.private-search {
    border: 1px solid var(--editor-border, #d2d1cb);
    border-radius: 8px;
    padding: 12px;
    margin: 12px 0;
    min-width: 0;
    overflow-wrap: anywhere;
}
.private-search summary {
    cursor: pointer;
    font-weight: 600;
    min-height: 44px;
    display: list-item;
    padding: 10px 0;
}
.private-search form,
.private-search label {
    display: grid;
    gap: 8px;
    min-width: 0;
}
.private-search__filters {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: end;
}
.private-search__filters label {
    flex: 1 1 125px;
}
.private-search input,
.private-search select,
.private-search button {
    min-height: 44px;
    min-width: 0;
    max-width: 100%;
}
.private-search ul {
    list-style: none;
    padding: 0;
    display: grid;
    gap: 10px;
}
.private-search li {
    border-top: 1px solid var(--editor-border, #d2d1cb);
    padding-top: 10px;
    display: grid;
    gap: 4px;
}
.private-search li span {
    font-size: 0.875rem;
}
.private-search li p {
    margin: 0;
    white-space: pre-wrap;
}
</style>
