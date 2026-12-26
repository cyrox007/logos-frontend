<template>
    <main class="container publication-list">
        <PageBreadcrumbs
            :items="[
                { label: 'Редакция', to: { name: 'editor-drafts' } },
                { label: 'Настройки сайта' }
            ]"
        />
        <header class="publication-list__header"><h1>Настройки сайта</h1></header>
        <p v-if="message" role="status">{{ message }}</p>
        <AsyncState
            v-if="error"
            type="error"
            title="Не удалось выполнить операцию"
            :message="error"
            action-label="Обновить"
            @action="load"
        />
        <form v-if="values" class="settings-form" @submit.prevent="saveSettings">
            <h2>Оформление и контакты</h2>
            <label v-for="field in fields" :key="field.key"
                >{{ field.label
                }}<input
                    v-model="values[field.key]"
                    :maxlength="field.max"
                    :required="field.required"
            /></label>
            <label
                >Последних материалов на главной<input
                    v-model.number="values.home_latest_limit"
                    type="number"
                    min="1"
                    max="12"
            /></label>
            <label
                ><input v-model="values.editorial_review_required" type="checkbox" /> Обязательная
                редакционная проверка</label
            >
            <fieldset v-for="key in ['menu', 'footer_menu']" :key="key">
                <legend>{{ key === 'menu' ? 'Главное меню' : 'Меню подвала' }}</legend>
                <label
                    ><input
                        type="checkbox"
                        :checked="values[key] === null"
                        @change="
                            values[key] = $event.target.checked
                                ? null
                                : defaultMenu.map(row => ({ ...row }))
                        "
                    />
                    Стандартное меню</label
                >
                <template v-if="values[key] !== null">
                    <div v-for="(row, index) in values[key]" :key="index" class="settings-row">
                        <label>Название<input v-model="row.label" required maxlength="70" /></label>
                        <label
                            >Внутренний адрес<input v-model="row.path" required maxlength="126"
                        /></label>
                        <button
                            class="button button--outline"
                            type="button"
                            @click="values[key].splice(index, 1)"
                        >
                            Убрать
                        </button>
                    </div>
                    <button
                        class="button button--outline"
                        type="button"
                        :disabled="values[key].length >= 12"
                        @click="values[key].push({ label: '', path: '' })"
                    >
                        Добавить пункт
                    </button>
                </template>
            </fieldset>
            <fieldset>
                <legend>Рекомендуемые материалы на главной</legend>
                <label
                    >Поиск опубликованных материалов<input v-model="featuredQuery" maxlength="160"
                /></label>
                <button class="button button--outline" type="button" @click="searchFeatured">
                    Найти материалы
                </button>
                <div v-for="row in featuredResults" :key="row.id" class="settings-row">
                    <span>{{ row.title }}</span
                    ><button
                        type="button"
                        class="button button--outline"
                        :disabled="
                            values.home_featured_ids.includes(row.id) ||
                            values.home_featured_ids.length >= 12
                        "
                        @click="
                            values.home_featured_ids.push(row.id);
                            featuredLabels[row.id] = row.title;
                        "
                    >
                        Добавить
                    </button>
                </div>
                <ol>
                    <li v-for="(id, index) in values.home_featured_ids" :key="id">
                        {{ featuredLabels[id] || 'Выбранный материал' }}
                        <button
                            type="button"
                            class="button button--outline"
                            :disabled="index === 0"
                            @click="moveFeatured(index, -1)"
                        >
                            ↑</button
                        ><button
                            type="button"
                            class="button button--outline"
                            :disabled="index === values.home_featured_ids.length - 1"
                            @click="moveFeatured(index, 1)"
                        >
                            ↓</button
                        ><button
                            type="button"
                            class="button button--outline"
                            @click="values.home_featured_ids.splice(index, 1)"
                        >
                            Убрать
                        </button>
                    </li>
                </ol>
            </fieldset>
            <button type="submit" class="button button--primary" :disabled="busy">
                Сохранить настройки
            </button>
        </form>
        <form v-if="values" class="settings-form" @submit.prevent="saveLogo">
            <h2>Изображение логотипа</h2>
            <p>
                Выберите подготовленное изображение из действующей медиатеки и явно подтвердите
                публичное отображение.
            </p>
            <button class="button button--outline" type="button" @click="loadMedia(false)">
                Загрузить изображения
            </button>
            <label
                >Файл<select v-model="logoAsset">
                    <option :value="null">Без изображения (текстовый логотип)</option>
                    <option
                        v-if="logoAsset && !media.some(row => row.id === logoAsset)"
                        :value="logoAsset"
                    >
                        Текущее изображение
                    </option>
                    <option v-for="row in media" :key="row.id" :value="row.id">
                        {{ row.name }}
                    </option>
                </select></label
            >
            <button
                v-if="mediaCursor"
                class="button button--outline"
                type="button"
                @click="loadMedia(true)"
            >
                Ещё изображения
            </button>
            <label>Альтернативный текст<input v-model="logoAlt" maxlength="300" /></label>
            <label
                ><input v-model="logoConfirmed" type="checkbox" /> Подтверждаю публикацию этого
                логотипа</label
            >
            <button class="button button--primary" type="submit" :disabled="busy || !logoConfirmed">
                Сохранить логотип
            </button>
        </form>
        <form v-if="values" class="settings-form" @submit.prevent="savePage">
            <h2>Информационные страницы</h2>
            <label
                >Страница<select v-model="selected" @change="selectPage">
                    <option value="">Новая страница</option>
                    <option v-for="row in pages" :key="row.slug" :value="row.slug">
                        {{ row.title }} · {{ row.slug }}
                    </option>
                </select></label
            >
            <label
                >Адрес<input
                    v-model="page.slug"
                    :readonly="!!selected"
                    required
                    maxlength="120"
                    pattern="[a-z0-9]+(-[a-z0-9]+)*"
            /></label>
            <label>Название<input v-model="page.title" required maxlength="200" /></label>
            <label>SEO-заголовок<input v-model="page.seo_title" maxlength="255" /></label>
            <label>SEO-описание<textarea v-model="page.seo_description" maxlength="500" /></label>
            <label>Текст<textarea v-model="page.text" maxlength="20000" rows="8" /></label>
            <label
                ><input v-model="page.is_published" type="checkbox" /> Опубликовать на сайте</label
            >
            <button type="submit" class="button button--primary" :disabled="busy">
                Сохранить страницу
            </button>
        </form>
    </main>
</template>
<script setup>
import { onMounted, ref } from 'vue';
import PageBreadcrumbs from '@/components/ui/PageBreadcrumbs.vue';
import AsyncState from '@/components/ui/AsyncState.vue';
import { defaultMenu, loadSiteSettings } from '@/domain/site-settings';
import PublicContentService from '@/API/PublicContentService';
const fields = [
    { key: 'site_name', label: 'Название сайта', max: 80, required: true },
    { key: 'wordmark', label: 'Текстовый логотип', max: 32, required: true },
    { key: 'tagline', label: 'Подзаголовок', max: 100 },
    { key: 'footer_description', label: 'Описание в подвале', max: 500 },
    { key: 'footer_title', label: 'Название в подвале', max: 120 },
    { key: 'footer_credit', label: 'Подпись в подвале', max: 120 },
    { key: 'home_description', label: 'Описание на главной', max: 500 },
    { key: 'seo_title', label: 'SEO-заголовок главной', max: 255, required: true },
    { key: 'seo_description', label: 'SEO-описание главной', max: 500 },
    { key: 'contact_email', label: 'Электронная почта', max: 254 }
];
const values = ref(null),
    version = ref(0),
    pages = ref([]),
    selected = ref(''),
    busy = ref(false),
    error = ref(''),
    message = ref('');
const blank = () => ({
    slug: '',
    title: '',
    seo_title: '',
    seo_description: '',
    text: '',
    is_published: false,
    expected_version: 0
});
const page = ref(blank());
const logoAsset = ref(null),
    logoAlt = ref(''),
    logoConfirmed = ref(false),
    media = ref([]),
    mediaCursor = ref(null);
const featuredQuery = ref(''),
    featuredResults = ref([]),
    featuredLabels = ref({});
function applyLogo(result) {
    logoAsset.value = result.logo?.asset_id || null;
    logoAlt.value = result.logo?.alt || '';
    logoConfirmed.value = false;
}
async function loadMedia(more) {
    try {
        const result = await request(
            'media' +
                (more && mediaCursor.value
                    ? '?before=' + encodeURIComponent(mediaCursor.value)
                    : '')
        );
        media.value = [
            ...(more ? media.value : []),
            ...result.items.filter(
                row =>
                    ['image/png', 'image/jpeg', 'image/webp'].includes(row.mime_type) &&
                    !row.is_public
            )
        ];
        mediaCursor.value = result.next_before;
    } catch (e) {
        error.value = e.message;
    }
}
async function searchFeatured() {
    try {
        featuredResults.value = (
            await PublicContentService.getPublications({ q: featuredQuery.value, limit: 24 })
        ).data.items;
    } catch {
        error.value = 'Не удалось найти материалы.';
    }
}
function moveFeatured(index, step) {
    const list = values.value.home_featured_ids;
    [list[index], list[index + step]] = [list[index + step], list[index]];
}
function saveLogo() {
    return perform(async () => {
        const result = await request('settings/logo', 'PUT', {
            expected_version: version.value,
            asset_id: logoAsset.value,
            alt: logoAlt.value,
            confirm_public: logoConfirmed.value
        });
        version.value = result.version;
        applyLogo(result);
        await loadSiteSettings(true);
    });
}
async function request(path, method = 'GET', body) {
    const response = await fetch('/api/editor/' + path, {
        method,
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        headers: body ? { 'Content-Type': 'application/json' } : {},
        body: body ? JSON.stringify(body) : undefined
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || 'Недостаточно полномочий');
    return result;
}
async function load() {
    error.value = '';
    try {
        const [s, p] = await Promise.all([request('settings'), request('pages')]);
        values.value = s.values;
        version.value = s.version;
        applyLogo(s);
        const settings = await loadSiteSettings();
        featuredLabels.value = Object.fromEntries(
            (settings.featured_materials || []).map(row => [row.id, row.title])
        );
        pages.value = p.items;
    } catch (e) {
        error.value = e.message;
    }
}
async function perform(fn) {
    if (busy.value) return;
    busy.value = true;
    error.value = '';
    message.value = '';
    try {
        await fn();
        message.value = 'Сохранено.';
    } catch (e) {
        error.value = e.message;
    } finally {
        busy.value = false;
    }
}
function saveSettings() {
    return perform(async () => {
        const result = await request('settings', 'PUT', {
            expected_version: version.value,
            values: values.value
        });
        values.value = result.values;
        version.value = result.version;
        await loadSiteSettings(true);
    });
}
async function selectPage() {
    page.value = blank();
    if (!selected.value) return;
    try {
        const { item } = await request('pages/' + encodeURIComponent(selected.value));
        if (item)
            page.value = {
                slug: item.slug,
                title: item.title,
                seo_title: item.seo_title || '',
                seo_description: item.seo_description || '',
                text: item.paragraphs.join('\n\n'),
                is_published: item.is_published,
                expected_version: item.version
            };
    } catch (e) {
        error.value = e.message;
    }
}
function savePage() {
    return perform(async () => {
        const { item } = await request('pages', 'PUT', page.value);
        selected.value = item.slug;
        pages.value = (await request('pages')).items;
        await selectPage();
        await loadSiteSettings(true);
    });
}
onMounted(load);
</script>
<style scoped>
.settings-form {
    display: grid;
    gap: 1rem;
    max-width: 45rem;
    margin-block: 1.5rem;
}
.settings-form label {
    display: grid;
    gap: 0.3rem;
}
.settings-form input:not([type='checkbox']),
.settings-form select,
.settings-form textarea {
    width: 100%;
    min-width: 0;
    font: inherit;
    padding: 0.6rem;
    border: 1px solid currentColor;
    border-radius: 0.35rem;
    background: transparent;
    color: inherit;
}
.settings-row {
    display: grid;
    gap: 0.5rem;
    margin-block: 0.6rem;
}
</style>
