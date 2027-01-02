<template>
    <EditorShell ref="editorShell">
        <main class="container publication-list">
            <EditorPageHeader title="Настройки сайта">
                <template #actions>
                    <RouterLink class="button button--outline" :to="{ name: 'editor-drafts' }"
                        >К каталогу</RouterLink
                    >
                </template>
            </EditorPageHeader>
            <p v-if="validationError" role="alert">{{ validationError }}</p>
            <p v-if="message" role="status">{{ message }}</p>
            <AsyncState
                v-if="error"
                type="error"
                title="Не удалось выполнить операцию"
                :message="error"
                action-label="Обновить"
                @action="reloadSettings"
            />
            <EditorTabs
                v-if="values"
                v-model="activeTab"
                :tabs="settingsTabs"
                label="Разделы настроек сайта"
            />
            <p v-if="settingsDirty" class="settings-dirty" role="status">
                Есть несохранённые общие настройки.
            </p>
            <p v-if="logoDirty" class="settings-dirty" role="status">
                Есть несохранённые изменения логотипа.
            </p>
            <p v-if="pageDirty" class="settings-dirty" role="status">
                Есть несохранённые изменения страницы.
            </p>
            <p v-if="activeTab !== 'pages' && pageSaveNotice" role="status">{{ pageSaveNotice }}</p>
            <p v-if="activeTab !== 'pages' && pageError" role="alert">{{ pageError }}</p>
            <p v-if="activeTab !== 'pages' && pageSaveError" role="alert">{{ pageSaveError }}</p>
            <p v-if="activeTab !== 'entry' && entryAccessDenied && entryError" role="alert">
                {{ entryError }}
            </p>
            <section
                v-if="values"
                v-show="activeTab === 'entry'"
                id="editor-panel-entry"
                role="tabpanel"
                aria-labelledby="editor-tab-entry"
                class="settings-form"
            >
                <h2 id="editor-entry-heading">Адрес входа редакции</h2>
                <p v-if="entryLoading" role="status">Проверяем редакционный адрес…</p>
                <p v-if="entryError" role="alert">{{ entryError }}</p>
                <button
                    v-if="entryError"
                    type="button"
                    class="button button--outline"
                    :disabled="entryBusy || entryLoading"
                    @click="loadEntry"
                >
                    Повторно запросить адрес
                </button>
                <template v-if="entryConfig">
                    <p>
                        Действующий путь: <code>{{ entryConfig.path }}</code>
                    </p>
                    <p v-if="!entryConfig.enabled">
                        Изменение из панели пока недоступно: нужна однократная настройка сервера.
                    </p>
                    <form v-else class="entry-form" @submit.prevent="saveEntry">
                        <p>
                            Новый путь заменит старый. Сохраните его в закладках. Смена адреса не
                            заменяет пароль и права доступа.
                        </p>
                        <label>
                            Новый адрес
                            <input
                                v-model="entryDraft"
                                autocomplete="off"
                                spellcheck="false"
                                maxlength="65"
                                required
                                :disabled="entryBusy || entryLoading"
                                @input="entryConfirmed = false"
                            />
                        </label>
                        <p v-if="entryDraft && !entryValid" role="status">
                            Используйте / и один сегмент из 3–64 строчных латинских букв, цифр и
                            дефисов. Служебные и публичные адреса заняты.
                        </p>
                        <label>
                            <input
                                v-model="entryConfirmed"
                                type="checkbox"
                                :disabled="entryBusy || entryLoading"
                            />
                            Подтверждаю: прежний адрес перестанет работать, новый нужно сохранить.
                        </label>
                        <p v-if="otherUnsaved" role="status">
                            Сначала сохраните другие изменения на этой странице.
                        </p>
                        <button
                            type="submit"
                            class="button button--primary"
                            :disabled="!entryCanSave"
                        >
                            {{ entryBusy ? 'Сохраняем адрес…' : 'Изменить адрес входа' }}
                        </button>
                    </form>
                    <button
                        v-if="entryMoved"
                        type="button"
                        class="button button--outline"
                        :disabled="entryBusy || busy || otherUnsaved || pageLoading"
                        @click="openCurrentEntry"
                    >
                        Перейти к действующему адресу
                    </button>
                </template>
            </section>
            <fieldset class="settings-guard" :disabled="entryBusy">
                <form
                    v-if="values"
                    v-show="generalTab"
                    class="settings-form"
                    novalidate
                    @input="clearValidation"
                    @change="clearValidation"
                    @submit.prevent="saveValidatedSettings"
                >
                    <section
                        id="editor-panel-appearance"
                        v-show="activeTab === 'appearance'"
                        role="tabpanel"
                        aria-labelledby="editor-tab-appearance"
                        data-settings-tab="appearance"
                        class="settings-tab-panel"
                    >
                        <h2>Оформление и контакты</h2>
                        <label
                            v-for="field in fields.filter(field => field.group === 'appearance')"
                            :key="field.key"
                            >{{ field.label
                            }}<input
                                v-model="values[field.key]"
                                :maxlength="field.max"
                                :required="field.required"
                        /></label>
                    </section>
                    <section
                        id="editor-panel-home"
                        v-show="activeTab === 'home'"
                        role="tabpanel"
                        aria-labelledby="editor-tab-home"
                        data-settings-tab="home"
                        class="settings-tab-panel"
                    >
                        <h2>Главная и SEO</h2>
                        <label
                            v-for="field in fields.filter(field => field.group === 'home')"
                            :key="field.key"
                            >{{ field.label
                            }}<input
                                v-model="values[field.key]"
                                :maxlength="field.max"
                                :required="field.required"
                        /></label>
                        <label>
                            Номер счётчика Яндекс Метрики (необязательно)
                            <input
                                :value="values.metrica_counter_id || ''"
                                inputmode="numeric"
                                pattern="[1-9][0-9]{0,9}"
                                maxlength="10"
                                autocomplete="off"
                                :disabled="entryBusy"
                                @input="values.metrica_counter_id = $event.target.value || null"
                            />
                        </label>
                        <p class="muted">
                            Пустое поле отключает аналитику. Только публичные страницы после
                            согласия посетителя; запись сессий и форм отключена. Перед включением
                            проверьте настройки счётчика и текст политики конфиденциальности сайта.
                        </p>
                        <label
                            >Последних материалов на главной<input
                                v-model.number="values.home_latest_limit"
                                type="number"
                                min="1"
                                max="12"
                        /></label>
                        <fieldset>
                            <legend>Рекомендуемые материалы на главной</legend>
                            <label
                                >Поиск опубликованных материалов<input
                                    v-model="featuredQuery"
                                    maxlength="160"
                            /></label>
                            <button
                                class="button button--outline"
                                type="button"
                                @click="searchFeatured"
                            >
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
                    </section>
                    <section
                        id="editor-panel-menu"
                        v-show="activeTab === 'menu'"
                        role="tabpanel"
                        aria-labelledby="editor-tab-menu"
                        data-settings-tab="menu"
                        class="settings-tab-panel"
                    >
                        <h2>Главное меню</h2>
                        <fieldset v-for="key in ['menu']" :key="key">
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
                                <div
                                    v-for="(row, index) in values[key]"
                                    :key="index"
                                    class="settings-row"
                                >
                                    <label
                                        >Название<input v-model="row.label" required maxlength="70"
                                    /></label>
                                    <label
                                        >Внутренний адрес<input
                                            v-model="row.path"
                                            required
                                            maxlength="126"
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
                    </section>
                    <section
                        id="editor-panel-footer"
                        v-show="activeTab === 'footer'"
                        role="tabpanel"
                        aria-labelledby="editor-tab-footer"
                        data-settings-tab="footer"
                        class="settings-tab-panel"
                    >
                        <h2>Подвал сайта</h2>
                        <label
                            v-for="field in fields.filter(field => field.group === 'footer')"
                            :key="field.key"
                            >{{ field.label
                            }}<input
                                v-model="values[field.key]"
                                :maxlength="field.max"
                                :required="field.required"
                        /></label>
                        <fieldset v-for="key in ['footer_menu']" :key="key">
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
                                <div
                                    v-for="(row, index) in values[key]"
                                    :key="index"
                                    class="settings-row"
                                >
                                    <label
                                        >Название<input v-model="row.label" required maxlength="70"
                                    /></label>
                                    <label
                                        >Внутренний адрес<input
                                            v-model="row.path"
                                            required
                                            maxlength="126"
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
                    </section>
                    <section
                        id="editor-panel-editorial"
                        v-show="activeTab === 'editorial'"
                        role="tabpanel"
                        aria-labelledby="editor-tab-editorial"
                        data-settings-tab="editorial"
                        class="settings-tab-panel"
                    >
                        <h2>Редакционная работа</h2>
                        <label
                            ><input v-model="values.editorial_review_required" type="checkbox" />
                            Обязательная редакционная проверка</label
                        >
                        <EditorIntegrationGrantPanel
                            v-if="activeTab === 'editorial'"
                            @session-changed="editorShell?.invalidate()"
                        />
                    </section>
                    <button type="submit" class="button button--primary" :disabled="busy">
                        Сохранить настройки
                    </button>
                </form>
                <form
                    v-if="values"
                    v-show="activeTab === 'logo'"
                    id="editor-panel-logo"
                    role="tabpanel"
                    aria-labelledby="editor-tab-logo"
                    class="settings-form"
                    @submit.prevent="saveLogo"
                >
                    <h2>Изображение логотипа</h2>
                    <p>
                        Выберите подготовленное изображение из действующей медиатеки и явно
                        подтвердите публичное отображение.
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
                        ><input v-model="logoConfirmed" type="checkbox" /> Подтверждаю публикацию
                        этого логотипа</label
                    >
                    <button
                        class="button button--primary"
                        type="submit"
                        :disabled="busy || !logoConfirmed"
                    >
                        Сохранить логотип
                    </button>
                </form>
                <form
                    v-if="values"
                    v-show="activeTab === 'pages'"
                    id="editor-panel-pages"
                    role="tabpanel"
                    aria-labelledby="editor-tab-pages"
                    class="settings-form"
                    @submit.prevent="savePage"
                >
                    <h2>Информационные страницы</h2>
                    <label
                        >Страница<select v-model="selected" @change="selectPage">
                            <option value="">Новая страница</option>
                            <option v-for="row in pages" :key="row.slug" :value="row.slug">
                                {{ row.title }} · {{ row.slug }}
                            </option>
                        </select></label
                    >
                    <p v-if="pageLoading" role="status">Загружаем выбранную страницу…</p>
                    <AsyncState
                        v-if="pageError"
                        type="error"
                        title="Страница не загружена"
                        :message="pageError"
                        action-label="Повторить загрузку"
                        @action="selectPage"
                    />
                    <p v-if="pageSaveNotice" role="status">{{ pageSaveNotice }}</p>
                    <p v-if="pageSaveError" role="alert">{{ pageSaveError }}</p>
                    <fieldset :disabled="!pageReady" class="page-fields">
                        <label
                            >Адрес<input
                                v-model="page.slug"
                                :readonly="!!selected || pageSavingHere"
                                required
                                maxlength="120"
                                pattern="[a-z0-9]+(-[a-z0-9]+)*"
                        /></label>
                        <label
                            >Название<input v-model="page.title" required maxlength="200"
                        /></label>
                        <label
                            >SEO-заголовок<input v-model="page.seo_title" maxlength="255"
                        /></label>
                        <label
                            >SEO-описание<textarea v-model="page.seo_description" maxlength="500" />
                        </label>
                        <label
                            >Текст<textarea v-model="page.text" maxlength="20000" rows="8" />
                        </label>
                        <label
                            ><input v-model="page.is_published" type="checkbox" /> Опубликовать на
                            сайте</label
                        >
                    </fieldset>
                    <button
                        type="submit"
                        class="button button--primary"
                        :disabled="busy || !pageReady"
                    >
                        Сохранить страницу
                    </button>
                </form>
            </fieldset>
        </main>
    </EditorShell>
</template>
<script setup>
import EditorShell from '@/components/editor/EditorShell.vue';
import EditorTabs from '@/components/editor/EditorTabs.vue';
import EditorIntegrationGrantPanel from '@/components/editor/EditorIntegrationGrantPanel.vue';
import { firstInvalidField, editorValidationMessage } from '@/domain/editor-form-validation.mjs';

import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue';
import { onBeforeRouteLeave } from 'vue-router';
import { resolveEditorEntryPath } from '@/domain/editor-entry-path.mjs';
import {
    parseEditorEntrySetting,
    editorEntryTarget,
    confirmedEditorEntryTarget
} from '@/domain/editor-entry-setting.mjs';
import EditorPageHeader from '@/components/editor/EditorPageHeader.vue';
import AsyncState from '@/components/ui/AsyncState.vue';
import { defaultMenu, loadSiteSettings } from '@/domain/site-settings';
import PublicContentService from '@/API/PublicContentService';
const fields = [
    { key: 'site_name', group: 'appearance', label: 'Название сайта', max: 80, required: true },
    { key: 'wordmark', group: 'appearance', label: 'Текстовый логотип', max: 32, required: true },
    { key: 'tagline', group: 'appearance', label: 'Подзаголовок', max: 100 },
    { key: 'footer_description', group: 'footer', label: 'Описание в подвале', max: 500 },
    { key: 'footer_title', group: 'footer', label: 'Название в подвале', max: 120 },
    { key: 'footer_credit', group: 'footer', label: 'Подпись в подвале', max: 120 },
    { key: 'home_description', group: 'home', label: 'Описание на главной', max: 500 },
    { key: 'seo_title', group: 'home', label: 'SEO-заголовок главной', max: 255, required: true },
    { key: 'seo_description', group: 'home', label: 'SEO-описание главной', max: 500 },
    { key: 'contact_email', group: 'appearance', label: 'Электронная почта', max: 254 }
];
const settingsTabs = [
    { id: 'appearance', label: 'Оформление' },
    { id: 'logo', label: 'Логотип' },
    { id: 'home', label: 'Главная и SEO' },
    { id: 'menu', label: 'Меню' },
    { id: 'footer', label: 'Подвал' },
    { id: 'editorial', label: 'Редакция' },
    { id: 'pages', label: 'Страницы' },
    { id: 'entry', label: 'Адрес входа' }
];
const validationError = ref('');
let invalidField = null;
function clearValidation(event) {
    if (event.target === invalidField && invalidField.validity.valid) {
        validationError.value = '';
        invalidField = null;
    }
}
const activeTab = ref('appearance');
const generalTab = computed(() => !['logo', 'pages', 'entry'].includes(activeTab.value));
const settingsSaved = ref('');
const logoSaved = ref('');
const pageSaved = ref('');
const snapshot = value => JSON.stringify(value);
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
pageSaved.value = snapshot(page.value);
const settingsDirty = computed(
    () => !!values.value && snapshot(values.value) !== settingsSaved.value
);
const pageDirty = computed(() => snapshot(page.value) !== pageSaved.value);
const loadedSelection = ref('');
const pageLoading = ref(false);
const pageError = ref('');
const pageSaveNotice = ref('');
const pageSaveError = ref('');
const pageSavingGeneration = ref(null);
const pageGeneration = ref(0);
let disposed = false;
const pageReady = computed(
    () =>
        !pageLoading.value &&
        loadedSelection.value === selected.value &&
        (!selected.value || page.value.slug === selected.value)
);
const pageSavingHere = computed(
    () => pageSavingGeneration.value !== null && pageSavingGeneration.value === pageGeneration.value
);
function isCurrentPage(generation, slug) {
    return !disposed && generation === pageGeneration.value && slug === selected.value;
}
function pageForm(item) {
    if (
        !item ||
        typeof item.slug !== 'string' ||
        typeof item.title !== 'string' ||
        !Array.isArray(item.paragraphs) ||
        !item.paragraphs.every(part => typeof part === 'string') ||
        !Number.isSafeInteger(item.version) ||
        item.version < 0 ||
        typeof item.is_published !== 'boolean'
    ) {
        throw new Error('Сервер не подтвердил данные страницы.');
    }
    return {
        slug: item.slug,
        title: item.title,
        seo_title: item.seo_title || '',
        seo_description: item.seo_description || '',
        text: item.paragraphs.join('\n\n'),
        is_published: item.is_published,
        expected_version: item.version
    };
}
const logoAsset = ref(null),
    logoAlt = ref(''),
    logoConfirmed = ref(false),
    media = ref([]),
    mediaCursor = ref(null);
const logoDirty = computed(
    () => !!values.value && snapshot([logoAsset.value, logoAlt.value]) !== logoSaved.value
);
const featuredQuery = ref(''),
    featuredResults = ref([]),
    featuredLabels = ref({});
function applyLogo(result) {
    logoAsset.value = result.logo?.asset_id || null;
    logoAlt.value = result.logo?.alt || '';
    logoConfirmed.value = false;
    logoSaved.value = snapshot([logoAsset.value, logoAlt.value]);
}
const editorShell = ref(null);
const entryConfig = ref(null);
const entryDraft = ref('');
const entryConfirmed = ref(false);
const entryError = ref('');
const entryAccessDenied = ref(false);
const entryBusy = ref(false);
const entryLoading = ref(false);
let entryGeneration = 0;
const otherUnsaved = computed(() => settingsDirty.value || logoDirty.value || pageDirty.value);
const entryValid = computed(
    () => !!entryDraft.value && resolveEditorEntryPath(entryDraft.value) === entryDraft.value
);
const entryMoved = computed(
    () => entryConfig.value && !window.location.pathname.startsWith(entryConfig.value.path + '/')
);
const entryCanSave = computed(
    () =>
        entryConfig.value?.enabled &&
        entryValid.value &&
        entryDraft.value !== entryConfig.value.path &&
        entryConfirmed.value &&
        !entryBusy.value &&
        !entryLoading.value &&
        !busy.value &&
        !pageLoading.value &&
        !otherUnsaved.value
);
function clearEntry() {
    entryGeneration++;
    entryConfig.value = null;
    entryDraft.value = '';
    entryConfirmed.value = false;
    entryLoading.value = false;
}
async function loadEntry() {
    if (entryBusy.value) return;
    const generation = ++entryGeneration;
    entryLoading.value = true;
    entryError.value = '';
    entryAccessDenied.value = false;
    entryConfirmed.value = false;
    try {
        const result = parseEditorEntrySetting(await request('settings/entry'));
        if (disposed || generation !== entryGeneration) return;
        entryConfig.value = result;
        entryDraft.value = result.path;
    } catch (e) {
        if (disposed || generation !== entryGeneration) return;
        entryConfig.value = null;
        entryError.value =
            e.status === 404
                ? 'Сервер пока не поддерживает изменение адреса из панели.'
                : 'Не удалось получить редакционный адрес. Повторите запрос.';
    } finally {
        if (!disposed && generation === entryGeneration) entryLoading.value = false;
    }
}
function openCurrentEntry() {
    if (
        !entryConfig.value ||
        busy.value ||
        entryBusy.value ||
        pageLoading.value ||
        otherUnsaved.value
    )
        return;
    window.location.assign(editorEntryTarget(entryConfig.value));
}
async function saveEntry() {
    if (!entryCanSave.value) return;
    const submitted = {
        path: entryDraft.value,
        expected_version: entryConfig.value.version,
        confirm: true
    };
    const generation = ++entryGeneration;
    entryBusy.value = true;
    entryError.value = '';
    entryAccessDenied.value = false;
    try {
        const result = await request('settings/entry', 'PUT', submitted);
        if (disposed || generation !== entryGeneration) return;
        const target = confirmedEditorEntryTarget(result, submitted);
        entryConfig.value = parseEditorEntrySetting(result);
        entryConfirmed.value = false;
        window.location.assign(target);
    } catch (e) {
        if (disposed || generation !== entryGeneration) return;
        entryConfirmed.value = false;
        entryConfig.value = null;
        entryError.value =
            e.status === 409
                ? 'Адрес уже изменился. Повторно запросите действующий адрес.'
                : 'Изменение не подтверждено. Не закрывайте страницу: повторно запросите действующий адрес.';
    } finally {
        if (!disposed) entryBusy.value = false;
    }
}
onBeforeRouteLeave(() => !entryBusy.value);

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
        const submitted = [logoAsset.value, logoAlt.value];
        const result = await request('settings/logo', 'PUT', {
            expected_version: version.value,
            asset_id: logoAsset.value,
            alt: logoAlt.value,
            confirm_public: logoConfirmed.value
        });
        const current = [logoAsset.value, logoAlt.value];
        version.value = result.version;
        applyLogo(result);
        if (current[0] !== submitted[0]) logoAsset.value = current[0];
        if (current[1] !== submitted[1]) logoAlt.value = current[1];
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
    if ([401, 403].includes(response.status)) {
        editorShell.value?.invalidate();
        clearEntry();
        if (path === 'settings/entry') {
            entryAccessDenied.value = true;
            entryError.value =
                response.status === 401
                    ? 'Сеанс редакции истёк. Войдите снова перед изменением адреса.'
                    : 'Недостаточно прав для изменения адреса. Повторно войдите с правами администратора.';
        }
    }
    const result = await response.json().catch(() => ({}));
    if (!response.ok) {
        const failure = new Error(result.detail || 'Недостаточно полномочий');
        failure.status = response.status;
        throw failure;
    }
    return result;
}
function reloadSettings() {
    if (busy.value) return;
    if (
        (settingsDirty.value || logoDirty.value) &&
        !window.confirm('Обновить настройки и отбросить несохранённые изменения?')
    )
        return;
    return load();
}
async function load() {
    error.value = '';
    try {
        const [s, p] = await Promise.all([request('settings'), request('pages')]);
        values.value = s.values;
        settingsSaved.value = snapshot(s.values);
        version.value = s.version;
        applyLogo(s);
        const settings = await loadSiteSettings();
        featuredLabels.value = Object.fromEntries(
            (settings.featured_materials || []).map(row => [row.id, row.title])
        );
        pages.value = p.items;
        await loadEntry();
    } catch (e) {
        error.value = e.message;
    }
}
async function perform(fn) {
    if (busy.value || entryBusy.value) return;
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
async function saveValidatedSettings(event) {
    const invalid = firstInvalidField(event.currentTarget);
    if (invalid) {
        activeTab.value = invalid.closest('[data-settings-tab]').dataset.settingsTab;
        await nextTick();
        invalidField = invalid;
        validationError.value = editorValidationMessage(invalid);
        invalid.focus();
        return;
    }
    validationError.value = '';
    invalidField = null;
    return saveSettings();
}
function saveSettings() {
    return perform(async () => {
        const submitted = JSON.parse(snapshot(values.value));
        const result = await request('settings', 'PUT', {
            expected_version: version.value,
            values: submitted
        });
        const next = { ...result.values };
        for (const key of Object.keys(submitted)) {
            if (snapshot(values.value[key]) !== snapshot(submitted[key]))
                next[key] = values.value[key];
        }
        settingsSaved.value = snapshot(result.values);
        values.value = next;
        version.value = result.version;
        await loadSiteSettings(true);
    });
}
async function selectPage() {
    const generation = ++pageGeneration.value;
    const slug = selected.value;
    loadedSelection.value = null;
    pageLoading.value = !!slug;
    pageError.value = '';
    page.value = blank();
    pageSaved.value = snapshot(page.value);
    if (!slug) {
        loadedSelection.value = '';
        return;
    }
    try {
        const { item } = await request('pages/' + encodeURIComponent(slug));
        if (!isCurrentPage(generation, slug)) return;
        const loaded = pageForm(item);
        if (loaded.slug !== slug) throw new Error('Сервер вернул другую страницу.');
        page.value = loaded;
        pageSaved.value = snapshot(loaded);
        loadedSelection.value = slug;
    } catch (e) {
        if (isCurrentPage(generation, slug)) pageError.value = e.message;
    } finally {
        if (isCurrentPage(generation, slug)) pageLoading.value = false;
    }
}
async function savePage() {
    if (busy.value || entryBusy.value || !pageReady.value) return;
    const generation = pageGeneration.value;
    const selection = selected.value;
    // Capture one identity and content/version for the write. A subsequent
    // selection or typing must never mutate the submitted payload or be
    // overwritten by the response for that payload.
    const submitted = { ...page.value };
    if (selection && submitted.slug !== selection) return;
    busy.value = true;
    pageSavingGeneration.value = generation;
    pageSaveNotice.value = '';
    pageSaveError.value = '';
    try {
        const { item } = await request('pages', 'PUT', submitted);
        if (disposed) return;
        const saved = pageForm(item);
        if (
            saved.slug !== submitted.slug ||
            saved.expected_version !== submitted.expected_version + 1
        ) {
            throw new Error('Сервер не подтвердил сохранение указанной страницы.');
        }
        let hasNewEdits = false;
        if (isCurrentPage(generation, selection) && page.value.slug === submitted.slug) {
            // Fields unchanged since submission may take the canonical response;
            // subsequent local edits survive, now against the confirmed version.
            const current = page.value;
            const next = { ...saved };
            for (const key of ['title', 'seo_title', 'seo_description', 'text', 'is_published']) {
                if (current[key] !== submitted[key]) {
                    next[key] = current[key];
                    hasNewEdits = true;
                }
            }
            page.value = next;
            pageSaved.value = snapshot(saved);
            selected.value = saved.slug;
            loadedSelection.value = saved.slug;
        }
        pageSaveNotice.value =
            'Страница «' +
            saved.slug +
            '» сохранена.' +
            (hasNewEdits ? ' Есть более новые правки: сохраните их отдельно.' : '');
        // Refresh navigation/list independently; do not reload the selected
        // form. In particular A's PUT must not reopen A when B is selected.
        try {
            const result = await request('pages');
            if (!disposed) pages.value = result.items;
            await loadSiteSettings(true);
        } catch {
            if (!disposed)
                pageSaveError.value =
                    'Страница сохранена, но список не обновился. Обновите список.';
        }
    } catch (e) {
        if (!disposed) pageSaveError.value = 'Страница «' + submitted.slug + '»: ' + e.message;
    } finally {
        if (!disposed) {
            pageSavingGeneration.value = null;
            busy.value = false;
        }
    }
}
onBeforeUnmount(() => {
    disposed = true;
    pageGeneration.value++;
    clearEntry();
});
onMounted(load);
</script>
<style scoped>
.settings-guard {
    border: 0;
    padding: 0;
    margin: 0;
    min-width: 0;
}
.entry-form {
    display: grid;
    gap: 8px;
}
.settings-form {
    display: grid;
    gap: 1rem;
    max-width: 45rem;
    margin-block: 1.5rem;
}
.settings-tab-panel {
    display: grid;
    gap: 10px;
    min-width: 0;
}
.settings-dirty {
    color: #695a2e;
    font-weight: 650;
    font-size: 13px;
    margin: 4px 0;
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
.page-fields {
    display: grid;
    gap: 1rem;
    min-width: 0;
    border: 0;
    padding: 0;
    margin: 0;
}
.settings-row {
    display: grid;
    gap: 0.5rem;
    margin-block: 0.6rem;
}
</style>
