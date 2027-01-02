<template>
    <EditorShell
        managed
        :capability="authorized ? capability : null"
        :section="adminSection"
        :material-query="materialQuery"
        :busy="busy || creating || publicationUnknown"
        @select="selectAdminSection"
    >
        <template #account>
            <button
                v-if="authorized"
                class="button button--outline"
                type="button"
                :disabled="
                    busy ||
                    researchDirty ||
                    researchWorking ||
                    importDialog?.working ||
                    mayLoseDraft ||
                    creationDirty ||
                    creationUnknown ||
                    !!categoryOutcomeUnknown
                "
                @click="logout"
            >
                Выйти
            </button>
        </template>
        <main class="container draft-workspace">
            <header class="draft-heading">
                <div class="draft-heading__title">
                    <h1>{{ pageHeading }}</h1>
                    <RouterLink
                        v-if="!listMode || createMode"
                        class="button button--outline"
                        :to="{ name: 'editor-drafts', query: materialQuery }"
                    >
                        К каталогу
                    </RouterLink>
                </div>
                <div
                    v-if="
                        catalogMode && authorized && draftListLoaded && adminSection === 'materials'
                    "
                    class="catalog-header-actions"
                >
                    <RouterLink
                        v-if="activeCategory && hasPermission('category')"
                        class="button button--outline"
                        :to="{ name: 'editor-categories', query: { selected: activeCategory.id } }"
                        >Настроить раздел</RouterLink
                    >
                    <RouterLink
                        v-if="hasPermission('category')"
                        class="button button--outline"
                        :to="{
                            name: 'editor-categories',
                            query: {
                                create: '1',
                                ...(activeCategory ? { parent: activeCategory.id } : {})
                            }
                        }"
                        >{{ activeCategory ? 'Создать подраздел' : 'Новый раздел' }}</RouterLink
                    >
                    <button
                        v-if="hasPermission('create') && hasPermission('write')"
                        type="button"
                        class="button button--primary"
                        ref="createEntry"
                        :disabled="busy"
                        @click="startCreation"
                    >
                        Новая статья
                    </button>
                    <button
                        v-if="canImportArticle"
                        type="button"
                        class="button button--outline"
                        :disabled="busy"
                        @click="openImport"
                    >
                        Импорт материала
                    </button>
                </div>
                <div
                    v-if="draft || createMode"
                    class="draft-heading__actions"
                    aria-label="Действия с материалом"
                >
                    <p
                        ref="draftStatus"
                        role="status"
                        aria-live="polite"
                        tabindex="-1"
                        class="draft-compact-status"
                        :class="{ 'draft-compact-status--empty': !compactStatus }"
                    >
                        {{ compactStatus }}
                    </p>
                    <button
                        class="button button--primary"
                        v-if="!editorLocked"
                        type="submit"
                        form="editor-draft-form"
                        :disabled="busy || (createMode ? !canCreate : !canSave)"
                    >
                        {{
                            creating || saving
                                ? 'Сохраняем…'
                                : confirmedCreation
                                ? 'Открыть сохранённый черновик'
                                : creationVerification
                                ? 'Проверить сохранение'
                                : creationUnknown
                                ? 'Повторить сохранение'
                                : 'Сохранить черновик'
                        }}
                    </button>
                    <button
                        v-if="draft && !editorLocked"
                        ref="previewToggle"
                        class="button button--outline"
                        type="button"
                        :disabled="!canUseSavedVersion"
                        :aria-expanded="previewOpen"
                        aria-controls="editor-panel-preview"
                        @click="togglePreview"
                    >
                        {{ previewOpen ? 'Скрыть предпросмотр' : 'Предпросмотр статьи' }}
                    </button>
                </div>
            </header>
            <p v-if="importAccountNotice" role="status" class="muted">{{ importAccountNotice }}</p>
            <p v-if="authorized && !capability" role="status">
                {{ capabilityError || 'Проверяем полномочия…' }}
            </p>
            <button
                v-if="authorized && capabilityError"
                class="button button--outline"
                type="button"
                @click="loadCapability"
            >
                Повторить проверку полномочий
            </button>
            <EditorMethodology
                v-if="
                    authorized &&
                    listMode &&
                    adminSection === 'methodology' &&
                    hasPermission('read') &&
                    capability?.uid
                "
                :key="
                    capability.uid + ':' + capability.role + ':' + capability.permissions.join(',')
                "
                :actor="capability.uid"
                :role="capability.role"
                :permissions="capability.permissions"
                @session-expired="askForKey"
                @dirty="researchDirty = $event"
            />
            <EditorAuthorNotes
                v-if="
                    authorized &&
                    listMode &&
                    adminSection === 'notes' &&
                    hasPermission('read') &&
                    capability?.uid
                "
                :key="
                    capability.uid + ':' + capability.role + ':' + capability.permissions.join(',')
                "
                :actor="capability.uid"
                :permissions="capability.permissions"
                @session-expired="askForKey"
                @dirty="researchDirty = $event"
            />
            <EditorResearchRegistry
                v-if="
                    authorized &&
                    listMode &&
                    adminSection === 'research' &&
                    hasPermission('read') &&
                    capability?.uid
                "
                :key="
                    capability.uid + ':' + capability.role + ':' + capability.permissions.join(',')
                "
                :actor="capability.uid"
                :role="capability.role"
                :permissions="capability.permissions"
                @session-expired="askForKey"
                @dirty="researchDirty = $event"
            />
            <EditorResearchSources
                v-if="
                    authorized &&
                    listMode &&
                    adminSection === 'sources' &&
                    hasPermission('read') &&
                    capability?.uid
                "
                :key="
                    capability.uid + ':' + capability.role + ':' + capability.permissions.join(',')
                "
                :actor="capability.uid"
                :editable="hasPermission('write')"
                :can-create="hasPermission('write') && hasPermission('create')"
                @session-expired="askForKey"
                @dirty="researchDirty = $event"
                @working="researchWorking = $event"
            />
            <EditorMediaPanel
                v-if="
                    authorized &&
                    listMode &&
                    adminSection === 'media' &&
                    hasPermission('media_read')
                "
                :request="request"
                draft-content=""
                :edit-disabled="true"
                :manage="hasPermission('media_write')"
                :library-only="true"
                class="draft-panel"
                @session-expired="askForKey"
            />
            <EditorAdministration
                v-if="
                    authorized &&
                    listMode &&
                    ((adminSection === 'users' && hasPermission('users')) ||
                        (adminSection === 'audit' && hasPermission('audit')))
                "
                :section="adminSection"
                :request="request"
                class="draft-panel"
                @session-expired="askForKey"
            />
            <AsyncState
                v-if="blocked"
                type="error"
                title="Редактор недоступен"
                message="Проверьте адрес черновика и подключение HTTPS."
            />
            <section v-else-if="qrPhoneId && !needsLogin" class="draft-panel draft-login">
                <h2>Подтвердить вход в Логос</h2>
                <p v-if="qrApproved" role="status">Вход подтверждён. Продолжайте на компьютере.</p>
                <template v-else-if="qrPhoneCode">
                    <p>Сравните код с тем, который показан на вашем компьютере.</p>
                    <p class="qr-code-number">
                        <strong>{{ qrPhoneCode }}</strong>
                    </p>
                    <p>Если вы не начинали этот вход, ничего не подтверждайте.</p>
                    <button
                        class="button button--primary"
                        type="button"
                        :disabled="busy"
                        @click="approvePhone"
                    >
                        Подтвердить вход
                    </button>
                </template>
                <p v-else-if="!busy && !error" role="status">
                    Запрос устарел. Отсканируйте новый QR на компьютере.
                </p>
                <RouterLink
                    class="button button--outline"
                    :to="{ name: 'editor-drafts' }"
                    @click="leaveQrPhone"
                >
                    К редакции
                </RouterLink>
            </section>
            <section v-else-if="needsLogin" class="draft-panel draft-login">
                <h2>Вход в редакцию</h2>
                <p v-if="qrPhoneId">Войдите на телефоне, чтобы подтвердить вход на компьютере.</p>
                <form v-if="!useKey" @submit.prevent="login">
                    <label for="editor-login">Логин</label>
                    <input
                        id="editor-login"
                        ref="loginInput"
                        v-model="loginName"
                        maxlength="64"
                        required
                        autocomplete="username"
                        autocapitalize="none"
                        spellcheck="false"
                    />
                    <label for="editor-password">Пароль</label>
                    <input
                        id="editor-password"
                        v-model="password"
                        type="password"
                        maxlength="128"
                        required
                        autocomplete="current-password"
                    />
                    <button class="button button--primary" :disabled="busy" type="submit">
                        {{ busy ? 'Входим…' : 'Войти' }}
                    </button>
                </form>
                <form v-else @submit.prevent="login">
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
                <div class="draft-actions">
                    <button
                        class="button button--outline"
                        type="button"
                        :disabled="busy"
                        @click="toggleLoginMode"
                    >
                        {{ useKey ? 'Войти по логину и паролю' : 'Войти по ключу редактора' }}
                    </button>
                    <button
                        v-if="!qrPhoneId && !qrDesktop"
                        class="button button--outline"
                        type="button"
                        :disabled="busy"
                        @click="startDesktopQr"
                    >
                        Войти по QR-коду
                    </button>
                </div>
                <section v-if="qrDesktop" class="editor-qr" aria-label="Вход через телефон">
                    <img
                        :src="qrDesktop.image"
                        width="200"
                        height="200"
                        alt="QR-код для подтверждения входа с телефона"
                    />
                    <p>Отсканируйте код телефоном и подтвердите только если коды совпадают.</p>
                    <p class="qr-code-number">
                        <strong>{{ qrDesktop.code }}</strong>
                    </p>
                    <p role="status">Ожидаем подтверждение на телефоне. Код действует 3 минуты.</p>
                    <button class="button button--outline" type="button" @click="cancelDesktopQr">
                        Отмена
                    </button>
                </section>
            </section>

            <LoadingSkeleton
                v-if="busy && !needsLogin && !draft && !draftListLoaded"
                variant="article"
                :label="listMode ? 'Загружаем черновики…' : 'Открываем черновик…'"
            />
            <AsyncState v-if="error" type="error" title="Операция не завершена" :message="error" />
            <button
                v-if="!busy && !draft && !draftListLoaded && !blocked && !needsLogin && error"
                class="button button--outline"
                type="button"
                @click="refresh"
            >
                {{ listMode ? 'Повторить загрузку' : 'Повторить открытие' }}
            </button>

            <section
                v-if="creationRoute && authorized && capability && !createMode"
                class="draft-panel"
                role="status"
            >
                <p>
                    {{
                        creationOwner && creationOwner !== capability.uid
                            ? 'Несохранённая статья принадлежит другой учётной записи. Войдите в исходную запись для продолжения.'
                            : 'Нет права создавать статьи в текущем сеансе.'
                    }}
                </p>
                <RouterLink
                    class="button button--outline"
                    :to="{ name: 'editor-drafts', query: materialQuery }"
                    >К каталогу</RouterLink
                >
            </section>

            <section
                v-if="catalogMode && authorized && draftListLoaded && adminSection === 'materials'"
                class="draft-panel catalog-panel"
                aria-label="Каталог разделов и материалов"
            >
                <div class="materials-workspace">
                    <nav aria-label="Рубрики материалов" class="material-rubrics">
                        <h2>Разделы</h2>
                        <button
                            class="button button--outline catalog-root"
                            type="button"
                            :aria-disabled="busy ? 'true' : null"
                            :aria-pressed="materialCategory === '' && !allArticles"
                            @click="filterMaterialCategory('')"
                        >
                            <svg
                                viewBox="0 0 24 24"
                                fill="none"
                                stroke="currentColor"
                                stroke-width="1.7"
                                width="19"
                                height="19"
                                aria-hidden="true"
                            >
                                <path
                                    d="m3 7 9-4 9 4-9 4-9-4Zm0 5 9 4 9-4M3 17l9 4 9-4"
                                    stroke-linecap="round"
                                    stroke-linejoin="round"
                                />
                            </svg>
                            Корень каталога
                        </button>
                        <button
                            v-if="capability && !hasPermission('category')"
                            class="button button--outline catalog-all-articles"
                            type="button"
                            :aria-disabled="busy ? 'true' : null"
                            :aria-pressed="allArticles"
                            @click="filterAllArticles"
                        >
                            Все статьи
                        </button>
                        <ul aria-label="Дерево разделов" class="catalog-tree">
                            <li
                                v-for="category in treeRows"
                                :key="category.id"
                                class="catalog-tree-row"
                                :data-depth="Math.min(category.depth, 6)"
                            >
                                <button
                                    v-if="category.branch"
                                    class="catalog-tree-toggle"
                                    type="button"
                                    :aria-expanded="category.expanded"
                                    :disabled="
                                        busy ||
                                        (category.id !== materialCategory &&
                                            categoryPath.some(row => row.id === category.id))
                                    "
                                    :aria-label="
                                        (category.expanded
                                            ? 'Свернуть раздел '
                                            : 'Раскрыть раздел ') + category.label
                                    "
                                    @click="toggleCatalogBranch(category)"
                                >
                                    <svg
                                        viewBox="0 0 16 16"
                                        width="14"
                                        height="14"
                                        fill="none"
                                        stroke="currentColor"
                                        stroke-width="1.6"
                                        aria-hidden="true"
                                    >
                                        <path
                                            :d="category.expanded ? 'M4 6l4 4 4-4' : 'm6 4 4 4-4 4'"
                                            stroke-linecap="round"
                                            stroke-linejoin="round"
                                        />
                                    </svg>
                                </button>
                                <span
                                    v-else
                                    class="catalog-tree-placeholder"
                                    aria-hidden="true"
                                ></span>
                                <button
                                    class="button button--outline catalog-tree-name"
                                    type="button"
                                    :aria-label="category.label"
                                    :title="category.label"
                                    :aria-disabled="busy ? 'true' : null"
                                    :aria-pressed="!allArticles && materialCategory === category.id"
                                    @click="filterMaterialCategory(category.id)"
                                >
                                    <svg
                                        viewBox="0 0 24 24"
                                        width="17"
                                        height="17"
                                        fill="none"
                                        stroke="currentColor"
                                        stroke-width="1.7"
                                        aria-hidden="true"
                                    >
                                        <path
                                            d="M3 6a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"
                                            stroke-linejoin="round"
                                        />
                                    </svg>
                                    <span
                                        >{{ category.title
                                        }}<small v-if="!category.visible"> (скрыта)</small
                                        ><small v-if="category.missingParent">
                                            (родитель недоступен)</small
                                        ></span
                                    >
                                </button>
                            </li>
                        </ul>
                        <p v-if="categoriesLoading" class="muted" role="status">
                            Загружаем рубрики…
                        </p>
                        <button
                            v-else-if="categoriesError"
                            class="button button--outline"
                            type="button"
                            @click="loadCategories"
                        >
                            Повторить загрузку рубрик
                        </button>
                    </nav>
                    <div class="material-results">
                        <label class="catalog-mobile-category"
                            >Раздел<select
                                aria-label="Раздел"
                                :value="allArticles ? 'all-articles' : materialCategory"
                                :disabled="busy"
                                @change="
                                    $event.target.value === 'all-articles'
                                        ? filterAllArticles()
                                        : filterMaterialCategory($event.target.value)
                                "
                            >
                                <option value="">Корень каталога</option>
                                <option
                                    v-if="(capability && !hasPermission('category')) || allArticles"
                                    value="all-articles"
                                >
                                    Все статьи
                                </option>
                                <option
                                    v-if="materialCategory && !activeCategory"
                                    :value="materialCategory"
                                >
                                    Недоступный раздел
                                </option>
                                <option
                                    v-for="category in categoryOptions"
                                    :key="category.id"
                                    :value="category.id"
                                >
                                    {{ category.label }}
                                </option>
                            </select></label
                        >
                        <p
                            v-if="categoriesLoading"
                            class="catalog-mobile-category-state muted"
                            role="status"
                        >
                            Загружаем рубрики…
                        </p>
                        <button
                            v-else-if="categoriesError"
                            class="button button--outline catalog-mobile-category-state"
                            type="button"
                            @click="loadCategories"
                        >
                            Повторить загрузку рубрик
                        </button>
                        <nav
                            v-if="materialCategory || allArticles"
                            class="catalog-location"
                            aria-label="Путь в каталоге"
                        >
                            <ol class="catalog-breadcrumbs">
                                <li>
                                    <button
                                        v-if="materialCategory || allArticles"
                                        type="button"
                                        :disabled="busy"
                                        @click="filterMaterialCategory('')"
                                    >
                                        Корень каталога</button
                                    ><span v-else aria-current="page">Корень каталога</span>
                                </li>
                                <li v-if="allArticles">
                                    <span aria-hidden="true">›</span
                                    ><span aria-current="page">Все статьи</span>
                                </li>
                                <li v-for="category in categoryPath" :key="category.id">
                                    <span aria-hidden="true">›</span
                                    ><button
                                        v-if="category.id !== materialCategory"
                                        type="button"
                                        :disabled="busy"
                                        @click="filterMaterialCategory(category.id)"
                                    >
                                        {{ category.title }}</button
                                    ><span v-else aria-current="page">{{ category.title }}</span>
                                </li>
                                <li v-if="materialCategory && !activeCategory">
                                    <span aria-hidden="true">›</span
                                    ><span aria-current="page">Недоступный раздел</span>
                                </li>
                            </ol>
                            <button
                                v-if="materialCategory"
                                type="button"
                                class="button button--outline catalog-up"
                                aria-label="На уровень выше"
                                :disabled="busy"
                                @click="filterMaterialCategory(activeCategory?.parentId || '')"
                            >
                                <span aria-hidden="true">↑</span
                                ><span class="catalog-up-label">На уровень выше</span>
                            </button>
                        </nav>
                        <h2 ref="catalogHeading" tabindex="-1" class="catalog-heading">
                            {{
                                allArticles
                                    ? 'Все статьи'
                                    : activeCategory
                                    ? activeCategory.title
                                    : materialCategory
                                    ? 'Недоступный раздел'
                                    : 'Корень каталога'
                            }}
                        </h2>
                        <p class="catalog-description">
                            {{
                                allArticles
                                    ? 'Все доступные вам статьи, включая закрытые для настройки рубрики.'
                                    : materialCategory
                                    ? 'Подразделы и статьи только этого раздела.'
                                    : 'Корневые разделы и статьи без рубрики.'
                            }}
                        </p>
                        <label class="catalog-mobile-status"
                            >Статус<select
                                aria-label="Статус материалов"
                                :value="materialStatus"
                                :disabled="busy"
                                @change="filterMaterials($event.target.value)"
                            >
                                <option
                                    v-for="filter in materialFilters"
                                    :key="filter.value"
                                    :value="filter.value"
                                >
                                    {{ filter.label }}
                                </option>
                            </select></label
                        >
                        <div class="catalog-filters" role="group" aria-label="Статус материалов">
                            <button
                                v-for="filter in materialFilters"
                                :key="filter.value"
                                class="button button--outline"
                                type="button"
                                :aria-disabled="busy ? 'true' : null"
                                :aria-pressed="materialStatus === filter.value"
                                @click="filterMaterials(filter.value)"
                            >
                                {{ filter.label }}
                            </button>
                        </div>
                        <ul
                            v-if="childCategories.length"
                            class="catalog-rows catalog-folders"
                            aria-label="Вложенные разделы"
                        >
                            <li
                                v-for="folder in childCategories"
                                :key="folder.id"
                                class="catalog-row catalog-card catalog-card--folder"
                            >
                                <button
                                    type="button"
                                    class="catalog-name"
                                    :aria-label="folder.title"
                                    :aria-describedby="'folder-type-' + folder.id"
                                    :disabled="busy"
                                    @click="filterMaterialCategory(folder.id)"
                                >
                                    <span
                                        class="catalog-icon catalog-icon--folder"
                                        aria-hidden="true"
                                        ><svg
                                            viewBox="0 0 24 24"
                                            fill="none"
                                            stroke="currentColor"
                                            stroke-width="1.7"
                                        >
                                            <path
                                                d="M3 6a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"
                                                stroke-linejoin="round"
                                            /></svg
                                    ></span>
                                    <span class="catalog-card-title"
                                        >{{ folder.title
                                        }}<small :id="'folder-type-' + folder.id"
                                            ><span>{{
                                                folder.visible ? 'Раздел' : 'Скрытый раздел'
                                            }}</span>
                                            · открывает вложенный уровень</small
                                        ></span
                                    >
                                </button>
                                <RouterLink
                                    v-if="hasPermission('category')"
                                    class="button button--outline"
                                    :to="{
                                        name: 'editor-categories',
                                        query: { selected: folder.id }
                                    }"
                                    :aria-label="'Настроить раздел ' + folder.title"
                                    >Настроить раздел</RouterLink
                                >
                            </li>
                        </ul>
                        <p v-if="!draftRows.length" class="catalog-empty" role="status">
                            {{ emptyMaterials }}
                        </p>
                        <ul
                            v-else
                            ref="materialList"
                            class="catalog-rows draft-list"
                            aria-label="Материалы"
                        >
                            <li
                                v-for="row in draftRows"
                                :key="row.publication_id"
                                tabindex="-1"
                                class="catalog-row catalog-card catalog-card--article"
                            >
                                <RouterLink
                                    v-if="materialStatusLabels[row.status]"
                                    class="catalog-name"
                                    :aria-label="row.title || 'Без названия'"
                                    :aria-describedby="'article-type-' + row.publication_id"
                                    :to="{
                                        name: 'editor-draft',
                                        params: { uid: row.publication_id },
                                        query: materialQuery
                                    }"
                                >
                                    <span
                                        class="catalog-icon catalog-icon--article"
                                        aria-hidden="true"
                                        ><svg
                                            viewBox="0 0 24 24"
                                            fill="none"
                                            stroke="currentColor"
                                            stroke-width="1.7"
                                        >
                                            <path
                                                d="M6 3h8l5 5v13H6zM14 3v6h5M9 13h7M9 16h7"
                                                stroke-linejoin="round"
                                                stroke-linecap="round"
                                            /></svg
                                    ></span>
                                    <span class="catalog-card-title"
                                        >{{ row.title || 'Без названия'
                                        }}<small :id="'article-type-' + row.publication_id"
                                            >Статья · обновлена
                                            <time :datetime="row.updated_at">{{
                                                formatDate(row.updated_at)
                                            }}</time></small
                                        ></span
                                    >
                                </RouterLink>
                                <span class="catalog-badge" :data-status="row.status">{{
                                    materialStatusLabels[row.status]
                                }}</span>
                                <div class="catalog-card-actions">
                                    <RouterLink
                                        class="button button--outline"
                                        :to="{
                                            name: 'editor-draft',
                                            params: { uid: row.publication_id },
                                            query: materialQuery
                                        }"
                                        :aria-label="
                                            (hasPermission('write')
                                                ? 'Редактировать статью '
                                                : 'Открыть статью ') + (row.title || 'Без названия')
                                        "
                                        >{{
                                            hasPermission('write')
                                                ? 'Редактировать статью'
                                                : 'Открыть статью'
                                        }}</RouterLink
                                    >
                                    <RouterLink
                                        v-if="row.status === 'published'"
                                        class="button button--outline"
                                        :to="{
                                            name: 'publication',
                                            params: {
                                                catName: row.category_slug || 'materials',
                                                slug: row.slug
                                            }
                                        }"
                                        >Открыть на сайте</RouterLink
                                    >
                                </div>
                            </li>
                        </ul>
                        <button
                            v-if="draftBefore !== null"
                            class="button button--outline"
                            type="button"
                            :aria-disabled="busy ? 'true' : null"
                            @click="loadMoreDrafts"
                        >
                            {{
                                materialPageLoading
                                    ? 'Загружаем…'
                                    : materialPageFailed
                                    ? 'Повторить загрузку'
                                    : 'Показать ещё'
                            }}
                        </button>
                        <p class="muted" role="status">{{ materialPageNotice }}</p>
                    </div>
                </div>
            </section>

            <EditorTabs
                v-if="(draft || createMode) && authorized"
                v-model="activeTab"
                :tabs="editorTabs"
            />
            <div
                class="draft-save-toast"
                role="status"
                aria-live="polite"
                aria-atomic="true"
                :class="{ 'draft-save-toast--empty': !saveToast }"
            >
                {{ saveToast }}
            </div>
            <section
                v-if="(draft || createMode) && showDraftAlerts"
                class="draft-panel editor-save-bar"
                aria-label="Требуется внимание"
            >
                <p
                    v-if="
                        createMode &&
                        (categoryOutcomeUnknown || categoryTitle.trim() || categorySlug)
                    "
                    class="muted"
                >
                    Завершите создание рубрики или очистите её форму во вкладке «Публикация».
                </p>
                <p v-if="createMode && creationUnknown" role="alert">
                    <template v-if="creationVerification">
                        {{ creationVerification }}
                    </template>
                    <template v-else>
                        Сохранение не подтверждено. Повторите сохранение: будет использован тот же
                        черновик и исходные данные.
                    </template>
                </p>
                <p
                    v-if="
                        createMode &&
                        !creationLocked &&
                        title.trim() &&
                        !slugPattern.test(createSlug)
                    "
                    class="muted"
                >
                    Проверьте короткий адрес на вкладке «Публикация».
                </p>
                <button
                    v-if="(publicationUnknown || restoreUnknown) && authorized"
                    class="button button--outline"
                    type="button"
                    :disabled="busy"
                    @click="refresh"
                >
                    {{
                        publicationUnknown
                            ? 'Проверить публикацию'
                            : 'Проверить состояние черновика'
                    }}
                </button>
                <template v-if="conflict !== null">
                    <p role="alert">
                        На сервере версия {{ conflict }}.
                        <span v-if="dirty || conflictHasLocalChanges"
                            >Ваши правки остались в форме.</span
                        >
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
                        <p
                            v-if="
                                materialStatusLabels[serverDraft.status] &&
                                Number.isInteger(serverDraft.state_version)
                            "
                        >
                            Состояние: {{ materialStatusLabels[serverDraft.status] }} · версия
                            состояния {{ serverDraft.state_version }}
                        </p>
                        <pre>{{ serverDraft.content }}</pre>
                        <button
                            class="button button--outline"
                            type="button"
                            :disabled="busy"
                            @click="useServer"
                        >
                            {{
                                dirty || conflictHasLocalChanges
                                    ? 'Отбросить мои правки'
                                    : 'Принять версию сервера'
                            }}
                        </button>
                    </details>
                </template>
            </section>
            <section
                v-if="draft && authorized && hasPermission('media_write')"
                v-show="activeTab === 'media'"
                id="editor-panel-media"
                role="tabpanel"
                aria-labelledby="editor-tab-media"
            >
                <EditorMediaPanel
                    v-if="draft && authorized && hasPermission('media_write')"
                    :request="request"
                    :draft-content="content"
                    :edit-disabled="!canEditImage"
                    :has-paragraph-position="imageParagraphEnd !== null"
                    :cover-enabled="hasPermission('publish')"
                    :cover-id="
                        pendingCover !== null && !rejectedCover
                            ? pendingCover.id
                            : draft.cover_asset_id || null
                    "
                    :can-change-cover="canChangeCover"
                    @select-cover="changeCover"
                    @insert-image="insertImage"
                    @update-image-alt="updateImageAlt"
                    @update-image-caption="updateImageCaption"
                    @remove-image="removeImage"
                    @toggle-image-pair="changeImagePair"
                    class="draft-panel"
                    @session-expired="askForKey"
                />
            </section>

            <section
                v-if="createMode && hasPermission('media_write')"
                v-show="activeTab === 'media'"
                id="editor-panel-media"
                role="tabpanel"
                aria-labelledby="editor-tab-media"
                class="draft-panel"
            >
                <h2>Медиа</h2>
                <p>
                    Сначала сохраните черновик. Затем здесь можно добавить изображения и обложку в
                    той же статье.
                </p>
            </section>
            <div v-if="rejectedCover" class="draft-panel">
                <p role="alert">
                    Сервер отклонил сохранение с выбранной обложкой. Возможно, файл удалён или
                    недоступен. Проверьте текст, отмените изменение обложки или выберите другое
                    изображение в медиатеке. Введённые правки остались в форме.
                </p>
                <button
                    type="button"
                    class="button button--outline"
                    :disabled="!canResolveRejectedCover"
                    @click="cancelRejectedCover"
                >
                    Отменить изменение обложки
                </button>
            </div>
            <p v-else-if="pendingCover !== null" class="muted" role="status">
                {{ pendingCover.id === null ? 'Обложка будет удалена' : 'Выбрана новая обложка' }}.
                Изменение ещё не сохранено. Повторите сохранение черновика.
            </p>

            <section
                v-if="(draft && draft.metadata !== undefined) || (creationRoute && creationOwner)"
                v-show="authorized && (draft || createMode) && activeTab === 'metadata'"
                id="editor-panel-metadata"
                role="tabpanel"
                aria-labelledby="editor-tab-metadata"
            >
                <EditorMetadataPanel
                    ref="metadataPanel"
                    :initial-mode="!draft"
                    :metadata="draft?.metadata ?? null"
                    :category-options="categoryOptions"
                    :primary-category="draft ? draft.category_id : createCategory || null"
                    :publication-id="draft ? props.uid : creationUid"
                    :can-manage-registry="!!draft && hasPermission('category')"
                    :can-attach="!!draft && hasPermission('media_write')"
                    :reset-token="metadataReset"
                    :request="request"
                    :disabled="
                        !authorized ||
                        (!draft && !createMode) ||
                        busy ||
                        creationLocked ||
                        editorLocked ||
                        publicationUnknown ||
                        restoreUnknown
                    "
                    :can-save="metadataCanSave"
                    :draft-version="draft?.version ?? 0"
                    :state-version="stateVersion"
                    @dirty="metadataDirty = $event"
                    @save="saveMetadata"
                    @session-expired="askForKey"
                />
            </section>
            <form
                v-if="draft || createMode"
                id="editor-draft-form"
                :novalidate="createMode"
                @submit.prevent="createMode ? createDraft() : save()"
                @invalid.capture="activeTab = 'content'"
            >
                <section
                    v-show="activeTab === 'content'"
                    id="editor-panel-content"
                    role="tabpanel"
                    aria-labelledby="editor-tab-content"
                    class="draft-panel draft-fields"
                >
                    <label for="editor-title">Заголовок</label>
                    <input
                        id="editor-title"
                        ref="titleInput"
                        v-model="title"
                        type="text"
                        required
                        maxlength="255"
                        :readonly="
                            (createMode && (busy || creationLocked)) ||
                            publishing ||
                            publicationUnknown ||
                            restoring ||
                            restoreUnknown ||
                            editorLocked
                        "
                    />
                    <label for="editor-body">Текст</label>
                    <div class="note-transfer-layout">
                        <EditorNoteTransfer
                            v-if="draft && authorized && hasPermission('write') && capability?.uid"
                            :key="capability.uid + ':' + draft.publication_id"
                            :actor="capability.uid"
                            :role="capability.role"
                            :permissions="capability.permissions"
                            :draft="draft"
                            :paragraph-end="imageSpot?.source === content ? imageSpot.end : null"
                            :available="canUseSavedVersion && !sourceInvalid"
                            @locked="transferLocked = $event"
                            @saved="acceptNoteTransfer"
                            @conflict="conflict = $event"
                            @session-expired="askForKey"
                        />
                        <VisualArticleEditor
                            :key="uid || 'new'"
                            ref="editorBody"
                            v-model="content"
                            @blur="rememberImageParagraph"
                            @tool="openVisualTool"
                            @source-invalid="sourceInvalid = $event"
                            :invalid-source="sourceInvalid"
                            :block-enabled="
                                !busy && !flowEditing && !articleBlockEditing && !sourceInvalid
                            "
                            :media-enabled="!!draft && hasPermission('media_write') && canEditImage"
                            :note-enabled="canEditImage"
                            :existing-tools="existingBlockTools"
                            :readonly="
                                (createMode && (busy || creationLocked)) ||
                                publishing ||
                                publicationUnknown ||
                                restoring ||
                                restoreUnknown ||
                                editorLocked
                            "
                        />
                    </div>
                    <details
                        v-show="noteOpen"
                        ref="footnoteDetails"
                        class="draft-blocks"
                        @toggle="noteClosed"
                    >
                        <summary>Сноски</summary>
                        <template v-if="footnotes.length">
                            <label for="editor-footnote-select">Выбрать сноску</label>
                            <select
                                id="editor-footnote-select"
                                :value="selectedFootnote"
                                @change="selectFootnote($event.target.value)"
                                :disabled="!canEditImage"
                            >
                                <option value="">Новая сноска</option>
                                <option v-for="note in footnotes" :key="note.id" :value="note.id">
                                    {{ note.number }}. {{ note.detail.slice(0, 80) }}
                                </option>
                            </select>
                        </template>
                        <p v-if="!selectedFootnote" class="muted">
                            Поставьте курсор в тексте, где нужна цифра сноски.
                        </p>
                        <label for="editor-footnote">Текст сноски</label>
                        <textarea
                            id="editor-footnote"
                            v-model="footnoteText"
                            rows="3"
                            maxlength="1000"
                            :disabled="!canEditImage"
                        ></textarea>
                        <label for="editor-footnote-source"
                            >HTTPS-ссылка на источник (необязательно)</label
                        >
                        <input
                            id="editor-footnote-source"
                            v-model="footnoteSource"
                            type="text"
                            inputmode="url"
                            maxlength="500"
                            :disabled="!canEditImage"
                        />
                        <button
                            type="button"
                            class="button button--outline"
                            :disabled="!canEditImage || !footnoteText.trim()"
                            @click="commitFootnote()"
                        >
                            {{
                                selectedFootnote ? 'Применить изменения сноски' : 'Вставить сноску'
                            }}
                        </button>
                        <button
                            v-if="selectedFootnote"
                            type="button"
                            class="button button--outline"
                            :disabled="!canEditImage"
                            @click="commitFootnote(true)"
                        >
                            Удалить сноску
                        </button>
                        <p v-if="footnoteError" role="status">{{ footnoteError }}</p>
                        <button type="button" class="button button--outline" @click="closeNote">
                            Закрыть сноски
                        </button>
                    </details>
                    <section
                        v-show="flowEditing || articleBlockEditing"
                        class="draft-blocks"
                        aria-label="Настройка блока"
                    >
                        <FlowBlockEditor
                            ref="flowBlockEditor"
                            compact
                            @return-focus="editorBody?.focusInsert()"
                            :model-value="content"
                            @update:model-value="applyLocalContent"
                            @editing-change="flowEditing = $event"
                            v-if="!articleBlockEditing"
                            :disabled="
                                busy ||
                                (createMode && (busy || creationLocked)) ||
                                publishing ||
                                publicationUnknown ||
                                restoring ||
                                restoreUnknown ||
                                editorLocked
                            "
                        />
                        <ArticleBlockEditor
                            ref="articleBlockEditor"
                            compact
                            @return-focus="editorBody?.focusInsert()"
                            :model-value="content"
                            @update:model-value="applyLocalContent"
                            @editing-change="articleBlockEditing = $event"
                            @navigation-insert="editorBody?.focus({ preventScroll: true })"
                            v-if="!flowEditing"
                            :disabled="
                                busy ||
                                (createMode && (busy || creationLocked)) ||
                                publishing ||
                                publicationUnknown ||
                                restoring ||
                                restoreUnknown ||
                                editorLocked
                            "
                        />
                    </section>
                </section>
                <section
                    v-show="activeTab === 'publication'"
                    id="editor-panel-publication"
                    role="tabpanel"
                    aria-labelledby="editor-tab-publication"
                    class="draft-panel draft-actions"
                >
                    <template v-if="createMode">
                        <h2>Параметры публикации</h2>
                        <label for="create-slug">Короткий адрес материала</label>
                        <input
                            id="create-slug"
                            v-model="createSlug"
                            @input="createSlugEdited = true"
                            required
                            maxlength="255"
                            :pattern="slugPattern.source"
                            autocapitalize="none"
                            spellcheck="false"
                            aria-describedby="create-slug-help"
                            :readonly="busy || creationLocked"
                        />
                        <p id="create-slug-help" class="muted">
                            Предложен из заголовка; можно изменить вручную. Уникальность проверит
                            сервер.
                        </p>
                        <label for="create-category">Категория (необязательно)</label>
                        <select
                            id="create-category"
                            ref="categorySelect"
                            v-model="createCategory"
                            :disabled="busy || creationLocked || categoriesLoading"
                        >
                            <option value="">Без категории</option>
                            <option
                                v-if="
                                    createCategory &&
                                    !categoryOptions.some(row => row.id === createCategory)
                                "
                                :value="createCategory"
                            >
                                Выбранная рубрика пока не подтверждена
                            </option>
                            <option
                                v-for="category in categoryOptions"
                                :key="category.id"
                                :value="category.id"
                            >
                                {{ category.label }}
                            </option>
                        </select>
                        <p v-if="categoriesLoading" class="muted" role="status">
                            Загружаем категории…
                        </p>
                        <p
                            v-else-if="!categoriesError && !categoryOptions.length"
                            class="muted"
                            role="status"
                        >
                            Категорий пока нет.
                        </p>
                        <AsyncState
                            v-if="categoriesError"
                            type="error"
                            title="Категории недоступны"
                            :message="categoriesError"
                            action-label="Повторить загрузку категорий"
                            @action="loadCategories"
                        />
                        <button
                            v-else-if="categoryRejected"
                            type="button"
                            class="button button--outline"
                            :disabled="busy"
                            @click="loadCategories"
                        >
                            Обновить категории
                        </button>
                        <button
                            v-if="hasPermission('category')"
                            ref="categoryOpen"
                            type="button"
                            class="button button--outline"
                            :aria-expanded="categoryFormOpen"
                            aria-controls="editor-category-form"
                            :disabled="
                                busy || creationLocked || categoriesLoading || !!categoriesError
                            "
                            @click="toggleCategoryForm"
                        >
                            {{ categoryFormOpen ? 'Скрыть форму рубрики' : 'Новая рубрика' }}
                        </button>
                        <p v-if="categoryNotice && !categoryFormOpen" class="muted" role="status">
                            {{ categoryNotice }}
                        </p>
                        <p class="muted">
                            Публикация станет доступной после первого сохранения черновика.
                        </p>
                    </template>
                    <template v-else>
                        <div
                            v-if="
                                publicationImageCount && !editorLocked && hasPermission('publish')
                            "
                            class="publication-images"
                        >
                            <p id="publication-images-note" class="muted">
                                Изображений в сохранённой версии: {{ publicationImageCount }}.
                                Читателям будут доступны только их копии в этой статье. Оригиналы
                                останутся в закрытой медиатеке.
                            </p>
                            <label>
                                <input
                                    type="checkbox"
                                    :checked="imagesApproved"
                                    :disabled="!canUseSavedVersion"
                                    aria-describedby="publication-images-note"
                                    @change="approvePublicationImages"
                                />
                                Опубликовать копии изображений
                            </label>
                        </div>
                        <EditorWorkflowPanel
                            v-if="lifecycleAvailable && draft && authorized && !editorLocked"
                            :path="draftPath"
                            :publication-id="props.uid"
                            :version="draft.version"
                            :state-version="stateVersion"
                            :publication-state="publicationState"
                            :published-version="publishedVersion"
                            :permissions="capability?.permissions || []"
                            :actor-uid="capability?.uid"
                            :ready="canUseSavedVersion"
                            :image-count="publicationImageCount"
                            :request="request"
                            @state="editorialWorkflow = $event"
                            @expired="askForKey"
                        />
                        <button
                            v-if="!editorLocked && hasPermission('publish')"
                            class="button button--outline"
                            type="button"
                            :disabled="!canPublish"
                            @click="publish"
                        >
                            {{ publishing ? 'Публикуем…' : 'Опубликовать' }}
                        </button>
                        <div
                            v-if="lifecycleAvailable && hasPermission('publish')"
                            class="draft-actions"
                        >
                            <label for="draft-category-change">Рубрика рабочей версии</label>
                            <select
                                id="draft-category-change"
                                :value="draft.category_id ?? ''"
                                :disabled="
                                    !canChangeLifecycle ||
                                    editorLocked ||
                                    categoriesLoading ||
                                    !!categoriesError
                                "
                                @change="
                                    changeLifecycle(
                                        'category',
                                        null,
                                        $event.target.value || null,
                                        $event.target
                                    )
                                "
                            >
                                <option value="">Без рубрики (Все материалы)</option>
                                <option
                                    v-for="category in categoryOptions"
                                    :key="category.id"
                                    :value="category.id"
                                >
                                    {{ category.label }}
                                </option>
                            </select>
                            <p v-if="categoriesError" class="muted">
                                {{ categoriesError }}
                                <button
                                    type="button"
                                    class="button button--outline"
                                    @click="loadCategories"
                                >
                                    Повторить
                                </button>
                            </p>
                            <p class="muted">
                                Рубрика на сайте изменится при следующей публикации. Материалы без
                                рубрики доступны в общем каталоге.
                            </p>
                            <button
                                v-if="
                                    publicationState === 'published' ||
                                    publicationState === 'pending'
                                "
                                type="button"
                                class="button button--outline"
                                :disabled="!canChangeLifecycle"
                                @click="changeLifecycle('withdraw')"
                            >
                                Снять с публикации
                            </button>
                            <button
                                v-if="publicationState !== 'archived'"
                                type="button"
                                class="button button--outline"
                                :disabled="!canChangeLifecycle"
                                @click="changeLifecycle('archive')"
                            >
                                В архив
                            </button>
                            <button
                                v-else
                                type="button"
                                class="button button--outline"
                                :disabled="!canChangeLifecycle"
                                @click="changeLifecycle('unarchive')"
                            >
                                Вернуть из архива
                            </button>
                            <button
                                type="button"
                                class="button button--outline"
                                :disabled="busy"
                                @click="loadPublishedHistory()"
                            >
                                История публикаций
                            </button>
                            <ul v-if="publicationHistory" class="history-list">
                                <li v-for="entry in publicationHistory" :key="entry.version">
                                    <strong>Версия {{ entry.version }} · {{ entry.title }}</strong>
                                    <button
                                        type="button"
                                        class="button button--outline"
                                        :disabled="!canChangeLifecycle || editorLocked"
                                        @click="changeLifecycle('restore_version', entry.version)"
                                    >
                                        Восстановить в черновик
                                    </button>
                                </li>
                            </ul>
                            <p
                                v-if="publicationHistory && !publicationHistory.length"
                                class="muted"
                            >
                                Опубликованных версий пока нет.
                            </p>
                            <button
                                v-if="publicationHistoryBefore !== null && publicationHistory"
                                type="button"
                                class="button button--outline"
                                :disabled="busy"
                                @click="loadPublishedHistory(true)"
                            >
                                Ещё версии
                            </button>
                        </div>
                    </template>
                </section>
            </form>
            <form
                v-if="createMode && authorized && draftListLoaded && hasPermission('category')"
                v-show="activeTab === 'publication' && categoryFormOpen && !creationLocked"
                id="editor-category-form"
                class="draft-panel draft-create"
                aria-labelledby="category-create-heading"
                aria-describedby="category-public-visibility"
                @submit.prevent="submitCategory"
                @keydown.esc.prevent.stop="toggleCategoryForm"
            >
                <h2 id="category-create-heading">Создание рубрики</h2>
                <p id="category-public-visibility" class="muted">
                    Новая рубрика сразу появится в публичном каталоге. Статья не будет опубликована.
                </p>
                <label for="category-title">Название рубрики</label>
                <input
                    id="category-title"
                    ref="categoryTitleInput"
                    v-model="categoryTitle"
                    required
                    maxlength="50"
                    :readonly="busy || !!categoryOutcomeUnknown"
                />
                <label for="category-slug">Короткий адрес рубрики</label>
                <input
                    id="category-slug"
                    v-model="categorySlug"
                    required
                    maxlength="255"
                    :pattern="slugPattern.source"
                    autocapitalize="none"
                    spellcheck="false"
                    aria-describedby="category-slug-help"
                    :readonly="busy || !!categoryOutcomeUnknown"
                />
                <p id="category-slug-help" class="muted">
                    Латинские строчные буквы, цифры и дефисы.
                </p>
                <label for="category-parent">Родительская рубрика</label>
                <select
                    id="category-parent"
                    v-model="categoryParent"
                    :disabled="
                        busy || categoriesLoading || !!categoriesError || !!categoryOutcomeUnknown
                    "
                >
                    <option value="">Верхний уровень</option>
                    <option
                        v-for="category in categoryOptions"
                        :key="category.id"
                        :value="category.id"
                    >
                        {{ category.label }}
                    </option>
                </select>
                <p v-if="categoryError" role="alert">{{ categoryError }}</p>
                <p v-if="categoryOutcomeUnknown" role="status">
                    Создание не подтверждено. Проверьте список рубрик перед повтором.
                </p>
                <button
                    v-if="categoryOutcomeUnknown"
                    type="button"
                    class="button button--outline"
                    :disabled="busy || categoriesLoading"
                    @click="checkCategoryOutcome"
                >
                    Проверить, создана ли рубрика
                </button>
                <button
                    v-else
                    type="submit"
                    class="button button--primary"
                    :disabled="busy || !canCreateCategory"
                >
                    Создать рубрику
                </button>
                <button
                    type="button"
                    class="button button--outline"
                    :disabled="busy"
                    @click="toggleCategoryForm"
                >
                    Закрыть форму
                </button>
            </form>

            <section
                v-if="previewOpen && canUseSavedVersion"
                v-show="activeTab === 'preview'"
                id="editor-panel-preview"
                role="tabpanel"
                aria-labelledby="editor-tab-preview"
                class="draft-panel draft-preview"
            >
                <h2 id="preview-heading" ref="previewHeading" tabindex="-1">Предпросмотр статьи</h2>
                <p class="muted">
                    Сохранённая версия {{ draft.version }}. Материал не опубликован.
                </p>
                <button type="button" class="button button--outline" @click="dismissPreview">
                    Вернуться к редактору
                </button>
                <LoadingSkeleton
                    v-if="previewLoading"
                    variant="article"
                    label="Загружаем предпросмотр…"
                />
                <AsyncState
                    v-else-if="previewStale"
                    type="error"
                    title="На сервере другая версия черновика"
                    message="Обновите черновик, затем откройте предпросмотр снова."
                    action-label="Обновить черновик"
                    @action="refreshForPreview"
                />
                <AsyncState
                    v-else-if="previewError"
                    type="error"
                    title="Не удалось открыть предпросмотр"
                    action-label="Повторить предпросмотр"
                    @action="loadPreview"
                />
                <article v-else-if="preview" class="article-sheet" aria-labelledby="preview-title">
                    <h3 id="preview-title">{{ preview.title }}</h3>
                    <p v-if="preview.metadata?.authors?.length">
                        Авторы: {{ preview.metadata.authors.map(author => author.name).join(', ') }}
                    </p>
                    <p v-if="preview.metadata?.abstract">{{ preview.metadata.abstract }}</p>
                    <p v-if="preview.metadata?.keywords?.length">
                        {{ preview.metadata.keywords.join(', ') }}
                    </p>
                    <ArticleSources :items="preview.metadata?.bibliography || []" />
                    <details v-if="previewSections.length" class="preview-outline">
                        <summary>Оглавление предпросмотра</summary>
                        <nav aria-label="Разделы предпросмотра">
                            <ul>
                                <li v-for="section in previewSections" :key="section.id">
                                    <button
                                        type="button"
                                        :class="{
                                            'preview-outline__subsection': section.level === 3
                                        }"
                                        @click="previewContent?.goToSection(section.id)"
                                    >
                                        {{ section.title }}
                                    </button>
                                </li>
                            </ul>
                        </nav>
                    </details>
                    <ArticleContent ref="previewContent" :html="preview.html" />
                </article>
            </section>

            <section
                v-if="createMode && hasPermission('read')"
                v-show="activeTab === 'history'"
                id="editor-panel-history"
                role="tabpanel"
                aria-labelledby="editor-tab-history"
                class="draft-panel"
            >
                <h2>История версий</h2>
                <p>История появится после первого сохранения черновика.</p>
            </section>
            <section
                v-if="canReadHistory"
                v-show="activeTab === 'history'"
                id="editor-panel-history"
                role="tabpanel"
                aria-labelledby="editor-tab-history"
                class="draft-panel draft-history"
            >
                <h2 id="history-heading">История версий</h2>
                <p class="muted">Просмотр версии не изменяет и не публикует черновик.</p>
                <button
                    type="button"
                    class="button button--outline"
                    aria-controls="editor-history"
                    ref="historyToggle"
                    :aria-expanded="historyOpen"
                    @click="toggleHistory"
                >
                    {{ historyOpen ? 'Скрыть историю' : 'Показать историю' }}
                </button>
                <div v-if="historyOpen" id="editor-history" class="history-body">
                    <LoadingSkeleton
                        v-if="historyLoading"
                        variant="article"
                        label="Загружаем историю…"
                    />
                    <AsyncState
                        v-if="historyError"
                        type="error"
                        title="Не удалось загрузить версии"
                        :action-label="historyBefore === null ? 'Повторить загрузку' : ''"
                        @action="loadHistory"
                    />
                    <AsyncState
                        v-if="historyLoaded && !historyRows.length"
                        title="Сохранённых версий пока нет"
                    />
                    <ul
                        v-if="historyRows.length"
                        ref="historyList"
                        class="history-list"
                        aria-label="Сохранённые версии"
                    >
                        <li v-for="row in historyRows" :key="row.version">
                            <button
                                class="button button--outline"
                                type="button"
                                :aria-pressed="selectedVersion === row.version"
                                :data-history-version="row.version"
                                @click="loadRevision(row.version)"
                            >
                                Версия {{ row.version }} · {{ row.title }}
                            </button>
                            <time :datetime="row.created_at">{{ formatDate(row.created_at) }}</time>
                        </li>
                    </ul>
                    <button
                        v-if="historyBefore !== null"
                        ref="historyMore"
                        :aria-disabled="historyLoading"
                        class="button button--outline"
                        type="button"
                        @click="loadHistory"
                    >
                        {{ historyError ? 'Повторить загрузку' : 'Показать более ранние' }}
                    </button>
                    <LoadingSkeleton
                        v-if="revisionLoading"
                        variant="article"
                        label="Загружаем версию…"
                    />
                    <AsyncState
                        v-if="revisionError"
                        type="error"
                        title="Не удалось открыть версию"
                        action-label="Повторить открытие"
                        @action="loadRevision(selectedVersion)"
                    />
                    <section v-if="revision" aria-labelledby="revision-heading">
                        <h3 id="revision-heading">Сравнение версий</h3>
                        <div class="revision-comparison">
                            <section aria-labelledby="selected-revision-heading">
                                <h4 id="selected-revision-heading">
                                    Выбранная версия {{ revision.version }}
                                </h4>
                                <p>{{ revision.title }}</p>
                                <pre tabindex="0" aria-labelledby="selected-revision-heading">{{
                                    revision.content
                                }}</pre>
                            </section>
                            <section aria-labelledby="saved-revision-heading">
                                <h4 id="saved-revision-heading">
                                    Текущая сохранённая версия {{ draft.version }}
                                </h4>
                                <p>{{ draft.title }}</p>
                                <pre tabindex="0" aria-labelledby="saved-revision-heading">{{
                                    draft.content
                                }}</pre>
                            </section>
                        </div>
                        <p v-if="dirty" class="muted">
                            Сначала сохраните или отмените свои правки.
                        </p>
                        <button
                            class="button button--outline"
                            type="button"
                            :disabled="!canRestore"
                            @click="restoreRevision"
                        >
                            {{ restoring ? 'Восстанавливаем…' : 'Восстановить как новую версию' }}
                        </button>
                    </section>
                </div>
            </section>
            <ArticleImportDialog
                ref="importDialog"
                :open="importOpen"
                :actor="authorized ? capability?.uid : null"
                :allowed="canImportArticle"
                :categories="categoryOptions"
                :initial-category="materialCategory"
                @close="importOpen = false"
                @complete="openImportedArticle"
                @session-expired="askForKey"
                @permission-changed="loadCapability"
                @actor-changed="importAccountChanged"
            />
        </main>
    </EditorShell>
</template>

<script setup>
import {
    computed,
    defineAsyncComponent,
    nextTick,
    onBeforeUnmount,
    onMounted,
    ref,
    watch
} from 'vue';
import EditorShell from '@/components/editor/EditorShell.vue';
import ArticleImportDialog from '@/components/editor/ArticleImportDialog.vue';
import EditorTabs from '@/components/editor/EditorTabs.vue';
import { initialDraftPayload, confirmedInitialDraft } from '@/domain/editor-initial-draft.mjs';
import {
    suggestedEditorSlug,
    catalogCategoryOptions,
    catalogChildren,
    catalogTreeRows,
    catalogBreadcrumb
} from '@/domain/editor-catalog.mjs';
import { editorSection } from '@/domain/editor-navigation.mjs';
import EditorAdministration from '@/components/editor/EditorAdministration.vue';
import EditorWorkflowPanel from '@/components/editor/EditorWorkflowPanel.vue';
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute, useRouter } from 'vue-router';
import AsyncState from '@/components/ui/AsyncState.vue';
import ArticleContent from '@/components/article/ArticleContent.vue';
import EditorMetadataPanel from '@/components/article/EditorMetadataPanel.vue';
import {
    MAX_METADATA_BYTES,
    metadataRequestBytes,
    metadataLifecyclePayload
} from '@/domain/editor-metadata-budget.mjs';
import ArticleSources from '@/components/article/ArticleSources.vue';
import ArticleBlockEditor from '@/components/article/ArticleBlockEditor.vue';
import EditorMediaPanel from '@/components/article/EditorMediaPanel.vue';
import FlowBlockEditor from '@/components/article/FlowBlockEditor.vue';
import VisualArticleEditor from '@/components/article/VisualArticleEditor.vue';
import LoadingSkeleton from '@/components/ui/LoadingSkeleton.vue';
import PublicContentService from '@/API/PublicContentService';
import {
    draftNeedsExitWarning,
    draftDiffersFromServer,
    draftWriteMatches,
    draftSavePayload,
    remainingCoverIntent
} from '@/domain/draft-save-state.mjs';
import {
    changeDraftFootnote,
    draftFootnotes,
    draftImageBlock,
    draftImageCount,
    draftImageLimitReached,
    draftImageParagraphEnd,
    footnoteSourceUrl,
    hasDraftImage,
    insertDraftFootnote,
    removeDraftImage,
    toggleDraftImagePair,
    updateDraftImageAlt,
    updateDraftImageCaption
} from '@/domain/editor-blocks.mjs';

const EditorResearchSources = defineAsyncComponent(() =>
    import('@/components/editor/EditorResearchSources.vue')
);
const EditorMethodology = defineAsyncComponent(() =>
    import('@/components/editor/EditorMethodology.vue')
);
const EditorNoteTransfer = defineAsyncComponent(() =>
    import('@/components/editor/EditorNoteTransfer.vue')
);
const EditorAuthorNotes = defineAsyncComponent(() =>
    import('@/components/editor/EditorAuthorNotes.vue')
);
const EditorResearchRegistry = defineAsyncComponent(() =>
    import('@/components/editor/EditorResearchRegistry.vue')
);
const props = defineProps({ uid: { type: String, default: null } });
const uidPattern = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;
const router = useRouter();
const route = useRoute();
const slugPattern = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const listMode = props.uid === null;
const blocked = (!listMode && !uidPattern.test(props.uid)) || window.location.protocol !== 'https:';
const draftListPath = '/api/editor/drafts';
const materialListPath = '/api/editor/materials';
const materialFilters = [
    { value: 'all', label: 'Все' },
    { value: 'draft', label: 'Черновики' },
    { value: 'published', label: 'Опубликованные' },
    { value: 'pending', label: 'Запланированные' },
    { value: 'withdrawn', label: 'Снятые с публикации' },
    { value: 'archived', label: 'Архив' }
];
const materialStatusLabels = {
    draft: 'Черновик',
    published: 'На сайте',
    pending: 'Запланирован',
    withdrawn: 'Снят с публикации',
    archived: 'В архиве'
};
const materialStatus = ref(
    materialFilters.some(item => item.value === route.query.status) ? route.query.status : 'all'
);
const allArticles = ref(route.query.view === 'all-articles');
const materialCategory = ref(
    !allArticles.value &&
        typeof route.query.category === 'string' &&
        uidPattern.test(route.query.category)
        ? route.query.category.toLowerCase()
        : ''
);
const materialQuery = computed(() => ({
    ...(materialStatus.value === 'all' ? {} : { status: materialStatus.value }),
    ...(allArticles.value
        ? { view: 'all-articles' }
        : materialCategory.value
        ? { category: materialCategory.value }
        : {})
}));
const emptyMaterials = computed(
    () =>
        ({
            all: 'Материалов пока нет',
            draft: 'Черновиков пока нет',
            published: 'Опубликованных статей пока нет',
            pending: 'Нет запланированных материалов',
            withdrawn: 'Нет снятых материалов',
            archived: 'Архив пуст'
        }[materialStatus.value])
);

const draftPath = draftListPath + '/' + encodeURIComponent(props.uid);
const draftRows = ref([]);
const materialList = ref(null);
const catalogHeading = ref(null);
const collapsedCatalogBranches = ref([]);
const materialPageNotice = ref('');
const materialPageLoading = ref(false);
const materialPageFailed = ref(false);
const draftBefore = ref(null);
const draftListLoaded = ref(false);
const titleInput = ref(null);
const metadataPanel = ref(null);
const createEntry = ref(null);
const importDialog = ref(null);
const importOpen = ref(false);
const importAccountNotice = ref('');
function openImport() {
    importAccountNotice.value = '';
    importOpen.value = true;
}
function importAccountChanged() {
    importAccountNotice.value =
        'Не удалось подтвердить исходную учётную запись. Импорт остановлен; войдите в прежнюю запись для продолжения.';
}
const createSlugEdited = ref(false);
const activeTab = ref('content');
const createSlug = ref('');
const createCategory = ref('');
const categoryOptions = ref([]);
const categoriesLoading = ref(false);
let categoryRequestGeneration = 0;
const categoriesError = ref('');
const categoryRejected = ref(false);
const categoryFormOpen = ref(false);
const categoryOpen = ref(null);
const categorySelect = ref(null);
const categoryTitleInput = ref(null);
const categoryTitle = ref('');
const categorySlug = ref('');
const categoryParent = ref('');
const categoryError = ref('');
const categoryNotice = ref('');
const categoryOutcomeUnknown = ref(null);
const canCreateCategory = computed(
    () =>
        hasPermission('category') &&
        !categoriesLoading.value &&
        !categoriesError.value &&
        !categoryOutcomeUnknown.value &&
        !!categoryTitle.value.trim() &&
        categoryTitle.value.trim().length <= 50 &&
        categorySlug.value.length <= 255 &&
        slugPattern.test(categorySlug.value) &&
        (!categoryParent.value ||
            categoryOptions.value.some(option => option.id === categoryParent.value))
);

const creating = ref(false);
const creationUnknown = ref(false);
const sourceInvalid = ref(false);
// A verified absence only permits correction on this same prospective UUID.
// Remember earlier uncertainty: a delayed commit can still claim that UUID.
const creationPreviouslyUnknown = ref(false);
const creationVerification = ref('');
const creationVerifyNotice =
    'Не удалось подтвердить результат первого сохранения. Проверьте сохранение ещё раз; правки сохранены в форме.';
const creationUid = ref(null);
const creationOwner = ref(null);
const creationAttempt = ref(null);
const confirmedCreation = ref(null);
const creationLocked = computed(
    () => !!creationAttempt.value && (creationUnknown.value || !!confirmedCreation.value)
);
const canCreate = computed(
    () =>
        createMode.value &&
        creationOwner.value === capability.value?.uid &&
        !!creationUid.value &&
        (creationLocked.value ||
            (!!title.value.trim() &&
                !sourceInvalid.value &&
                title.value.length <= 255 &&
                !flowEditing.value &&
                !articleBlockEditing.value &&
                metadataPanel.value?.initialReady &&
                !categoryOutcomeUnknown.value &&
                !categoryTitle.value.trim() &&
                !categorySlug.value &&
                !categoriesLoading.value &&
                createSlug.value.length <= 255 &&
                slugPattern.test(createSlug.value) &&
                (!createCategory.value ||
                    categoryOptions.value.some(option => option.id === createCategory.value))))
);
const sessionPath = '/api/editor/session';
const key = ref('');
const keyInput = ref(null);
const loginName = ref('');
const password = ref('');
const loginInput = ref(null);
const useKey = ref(false);
const qrPhoneId = ref('');
function scannedQr() {
    const hash = route.hash;
    return route.name === 'editor-drafts' &&
        hash.startsWith('#qr=') &&
        uidPattern.test(hash.slice(4))
        ? hash.slice(4).toLowerCase()
        : '';
}
const qrPhoneCode = ref('');
const qrApproved = ref(false);
const qrDesktop = ref(null);
let qrPoll = null;
let qrTimer = null;
const title = ref('');
const content = ref('');
watch(title, value => {
    if (
        listMode &&
        route.query.mode === 'create' &&
        !createSlugEdited.value &&
        !creationLocked.value
    )
        createSlug.value = suggestedEditorSlug(value);
});
const metadataDirty = ref(false);
const metadataReset = ref(0);
const flowEditing = ref(false);
const articleBlockEditing = ref(false);
const draft = ref(null);
const serverDraft = ref(null);
const conflict = ref(null);
const editorBody = ref(null);
const footnoteDetails = ref(null);
const articleBlockEditor = ref(null);
const flowBlockEditor = ref(null);
const noteOpen = ref(false);
const existingBlockTools = computed(() => [
    ...(flowBlockEditor.value?.menuItems || []),
    ...(articleBlockEditor.value?.menuItems || [])
]);
const imageSpot = ref(null);
const footnoteSpot = ref(null);
const footnoteText = ref('');
const footnoteSource = ref('');
const footnoteError = ref('');
const selectedFootnote = ref('');
const footnotes = computed(() => draftFootnotes(content.value));
let footnoteSnapshot = null;
const busy = ref(false);
const saving = ref(false);
const restoring = ref(false);
const restoreUnknown = ref(false);
const autosavePaused = ref(false);
const uncertainSave = ref(null);
const pendingCover = ref(null);
// Only a definitive server rejection permits abandoning the pending cover.
const rejectedCover = ref(false);
const publishing = ref(false);
const publishedVersion = ref(null);
const publicationState = ref('draft');
const lifecycleAvailable = ref(false);
const editorialWorkflow = ref(null);
const stateVersion = ref(0);
const transferLocked = ref(false);
const editorLocked = computed(
    () =>
        transferLocked.value ||
        publicationState.value === 'archived' ||
        (!lifecycleAvailable.value && publishedVersion.value !== null)
);
const publicationHistory = ref(null);
const publicationHistoryBefore = ref(null);
const publicationHistoryLoading = ref(false);
const publicationUnknown = ref(false);
const draftStatus = ref(null);
const publicationNotice = ref('');
const needsLogin = ref(false);
const authorized = ref(false);
const capability = ref(null);
const researchDirty = ref(false),
    researchWorking = ref(false);
watch(
    [
        authorized,
        () => capability.value?.uid,
        () => capability.value?.role,
        () => capability.value?.permissions?.join(',')
    ],
    () => editorBody.value?.resetHistory(),
    { flush: 'sync' }
);

const capabilityError = ref('');
const adminSection = computed(() =>
    authorized.value && listMode
        ? editorSection(route.query.section, capability.value?.permissions || [])
        : 'materials'
);
const creationRoute = computed(() => listMode && route.query.mode === 'create');
const createMode = computed(
    () =>
        creationRoute.value &&
        authorized.value &&
        hasPermission('create') &&
        hasPermission('write') &&
        !!capability.value?.uid &&
        (!creationOwner.value || creationOwner.value === capability.value.uid) &&
        adminSection.value === 'materials'
);
const catalogMode = computed(() => listMode && !creationRoute.value);
const canImportArticle = computed(
    () =>
        authorized.value &&
        catalogMode.value &&
        adminSection.value === 'materials' &&
        capability.value?.role === 'admin' &&
        ['create', 'write', 'media_write'].every(hasPermission)
);
function openImportedArticle(uid) {
    importOpen.value = false;
    void router.push({ name: 'editor-draft', params: { uid }, query: materialQuery.value });
}
const activeCategory = computed(() =>
    categoryOptions.value.find(row => row.id === materialCategory.value)
);
const childCategories = computed(() =>
    allArticles.value ? [] : catalogChildren(categoryOptions.value, materialCategory.value)
);
const categoryPath = computed(() =>
    catalogBreadcrumb(categoryOptions.value, materialCategory.value)
);
const treeRows = computed(() =>
    catalogTreeRows(categoryOptions.value, collapsedCatalogBranches.value, materialCategory.value)
);
function toggleCatalogBranch(category) {
    if (busy.value || !category.branch) return;
    const next = new Set(collapsedCatalogBranches.value);
    if (category.expanded) {
        // Never fold away the currently selected child and its path.
        if (
            categoryPath.value.some(row => row.id === category.id) &&
            category.id !== materialCategory.value
        )
            return;
        next.add(category.id);
    } else next.delete(category.id);
    collapsedCatalogBranches.value = [...next];
}
const pageHeading = computed(() =>
    !listMode
        ? 'Черновик материала'
        : createMode.value
        ? 'Новая статья'
        : {
              research: 'Исследования',
              notes: 'Заметки',
              methodology: 'Методология',
              sources: 'Источники',
              media: 'Медиатека',
              users: 'Пользователи',
              audit: 'Журнал'
          }[adminSection.value] || 'Статьи и разделы'
);
const creationDirty = computed(
    () =>
        creationRoute.value &&
        (!!title.value.trim() ||
            !!content.value ||
            !!createSlug.value ||
            metadataDirty.value ||
            createCategory.value !== materialCategory.value ||
            !!categoryTitle.value.trim() ||
            !!categorySlug.value ||
            !!creationAttempt.value)
);
const editorTabs = computed(() => [
    { id: 'content', label: 'Текст' },
    { id: 'publication', label: 'Публикация' },
    ...(createMode.value || draft.value?.metadata !== undefined
        ? [{ id: 'metadata', label: 'Сведения и источники' }]
        : []),
    ...(hasPermission('media_write') ? [{ id: 'media', label: 'Медиа' }] : []),
    ...(canReadHistory.value || (createMode.value && hasPermission('read'))
        ? [{ id: 'history', label: 'История' }]
        : []),
    ...(previewOpen.value ? [{ id: 'preview', label: 'Предпросмотр' }] : [])
]);
function startCreation() {
    if (!catalogMode.value || !hasPermission('create') || !hasPermission('write') || busy.value)
        return;
    void router.push({ name: 'editor-drafts', query: { ...materialQuery.value, mode: 'create' } });
}
watch(createMode, async value => {
    if (!value) return;
    if (!creationOwner.value) {
        creationOwner.value = capability.value.uid;
        creationUid.value = crypto.randomUUID();
        createCategory.value = materialCategory.value;
        activeTab.value = 'content';
    }
    await nextTick();
    titleInput.value?.focus();
});
function resetCreation() {
    editorBody.value?.resetHistory();
    sourceInvalid.value = false;
    title.value = content.value = createSlug.value = createCategory.value = '';
    createSlugEdited.value = false;
    creationOwner.value =
        creationUid.value =
        creationAttempt.value =
        confirmedCreation.value =
            null;
    creationUnknown.value = false;
    creationPreviouslyUnknown.value = false;
    creationVerification.value = '';
    metadataDirty.value = false;
    metadataReset.value++;
    categoryFormOpen.value = false;
    categoryTitle.value = categorySlug.value = categoryParent.value = '';
    categoryError.value = categoryNotice.value = '';
    categoryOutcomeUnknown.value = null;
}
watch(
    () => route.query.mode,
    (next, previous) => {
        if (previous === 'create' && next !== 'create') resetCreation();
    }
);
function selectAdminSection(section) {
    if (!listMode || !authorized.value || busy.value || creating.value || publicationUnknown.value)
        return;
    const next = editorSection(section, capability.value?.permissions || []);
    if (next === adminSection.value && !createMode.value) return;
    void router.push({
        query: { ...materialQuery.value, ...(next === 'materials' ? {} : { section: next }) }
    });
}
let capabilityGeneration = 0;
function hasPermission(action) {
    return capability.value?.permissions.includes(action) === true;
}
async function loadCapability() {
    const own = ++capabilityGeneration;
    capability.value = null;
    capabilityError.value = '';
    try {
        const result = await request('/api/editor/me');
        if (own !== capabilityGeneration || !authorized.value) return;
        if (result.status === 401) return askForKey();
        if (result.status !== 200 || !Array.isArray(result.body?.permissions)) throw new Error();
        if (authorized.value) capability.value = result.body;
    } catch {
        if (own === capabilityGeneration && authorized.value)
            capabilityError.value = 'Не удалось проверить полномочия.';
    }
}
watch(authorized, value => {
    if (value) loadCapability();
    else {
        capability.value = null;
        capabilityGeneration++;
    }
});
const error = ref('');
const exitWarning = 'Есть несохранённые изменения. Покинуть редактор?';
const requests = new AbortController();
const dirty = computed(
    () =>
        draft.value !== null &&
        (title.value !== draft.value.title ||
            content.value !== draft.value.content ||
            pendingCover.value !== null)
);
const conflictHasLocalChanges = computed(
    () =>
        conflict.value !== null &&
        draftDiffersFromServer(title.value, content.value, serverDraft.value, pendingCover.value)
);
const mayLoseDraft = computed(() =>
    draftNeedsExitWarning({
        dirty: dirty.value || metadataDirty.value || transferLocked.value,
        saving: saving.value,
        uncertainSave: uncertainSave.value,
        conflict: conflict.value,
        flowEditing: flowEditing.value,
        articleBlockEditing: articleBlockEditing.value
    })
);
const canSave = computed(
    () =>
        authorized.value &&
        hasPermission('write') &&
        !flowEditing.value &&
        !articleBlockEditing.value &&
        (uncertainSave.value !== null ||
            (!sourceInvalid.value && dirty.value && !!title.value.trim())) &&
        !rejectedCover.value &&
        conflict.value === null &&
        !editorLocked.value &&
        !publicationUnknown.value &&
        !restoreUnknown.value
);
const canAutosave = computed(() => canSave.value && !busy.value && !autosavePaused.value);
const canUseSavedVersion = computed(
    () =>
        authorized.value &&
        !flowEditing.value &&
        !articleBlockEditing.value &&
        !busy.value &&
        draft.value !== null &&
        uncertainSave.value === null &&
        !dirty.value &&
        !metadataDirty.value &&
        conflict.value === null &&
        !editorLocked.value &&
        !publicationUnknown.value &&
        !restoreUnknown.value
);
const canResolveRejectedCover = computed(
    () =>
        rejectedCover.value &&
        pendingCover.value !== null &&
        authorized.value &&
        draft.value !== null &&
        !busy.value &&
        uncertainSave.value === null &&
        conflict.value === null &&
        !editorLocked.value &&
        !publicationUnknown.value &&
        !restoreUnknown.value
);
const canChangeCover = computed(
    () =>
        canUseSavedVersion.value ||
        (canResolveRejectedCover.value && !flowEditing.value && !articleBlockEditing.value)
);
const canEditImage = computed(
    () =>
        authorized.value &&
        !sourceInvalid.value &&
        (!!draft.value || createMode.value) &&
        !creationLocked.value &&
        !flowEditing.value &&
        !articleBlockEditing.value &&
        !busy.value &&
        conflict.value === null &&
        !editorLocked.value &&
        !publicationUnknown.value &&
        !restoreUnknown.value
);
const publicationImageCount = computed(
    () => draftImageCount(draft.value?.content ?? '') + (draft.value?.cover_asset_id ? 1 : 0)
);
const approvedImageVersion = ref(null);
const imagesApproved = computed(
    () => approvedImageVersion.value !== null && approvedImageVersion.value === draft.value?.version
);
const canPublish = computed(
    () =>
        hasPermission('publish') &&
        canUseSavedVersion.value &&
        (publicationState.value !== 'published' ||
            draft.value?.version !== publishedVersion.value) &&
        (!publicationImageCount.value || imagesApproved.value) &&
        editorialWorkflow.value?.status !== 'scheduled' &&
        (!editorialWorkflow.value?.required || editorialWorkflow.value.status === 'approved')
);
watch(
    [draft, canUseSavedVersion],
    () => {
        approvedImageVersion.value = null;
    },
    { flush: 'sync' }
);

function approvePublicationImages(event) {
    approvedImageVersion.value =
        event.target.checked && canUseSavedVersion.value && publicationImageCount.value
            ? draft.value.version
            : null;
}

const imageParagraphEnd = computed(() => {
    const spot = imageSpot.value;
    if (!spot || spot.uid !== props.uid || spot.source !== content.value) return null;
    return spot.end;
});

async function openVisualTool(tool) {
    editorBody.value?.captureSelection();
    if (tool === 'media' && draft.value && hasPermission('media_write') && canEditImage.value) {
        activeTab.value = 'media';
        await nextTick();
        document.getElementById('editor-tab-media')?.focus({ preventScroll: true });
    } else if (tool === 'note' && canEditImage.value && footnoteDetails.value) {
        noteOpen.value = true;
        await nextTick();
        footnoteDetails.value.open = true;
        document.getElementById('editor-footnote')?.focus();
    } else if (!busy.value && !flowEditing.value && !articleBlockEditing.value) {
        if (tool === 'flow' || tool.startsWith('flow-edit:')) flowBlockEditor.value?.openTool(tool);
        else articleBlockEditor.value?.openTool(tool);
    }
}
function noteClosed() {
    if (footnoteDetails.value && !footnoteDetails.value.open) noteOpen.value = false;
}
function closeNote() {
    noteOpen.value = false;
    if (footnoteDetails.value) footnoteDetails.value.open = false;
    editorBody.value?.focusInsert();
}

function rememberImageParagraph({ target }) {
    footnoteSpot.value = {
        uid: props.uid,
        source: content.value,
        end: target.selectionEnd
    };
    footnoteError.value = '';
    const end =
        target.selectionStart === target.selectionEnd
            ? draftImageParagraphEnd(content.value, target.selectionStart)
            : null;
    imageSpot.value = end === null ? null : { uid: props.uid, source: content.value, end };
}

function selectFootnote(id) {
    const note = footnotes.value.find(item => item.id === id);
    selectedFootnote.value = note?.id ?? '';
    footnoteText.value = note?.detail ?? '';
    footnoteSource.value = note?.source ?? '';
    footnoteError.value = '';
    footnoteSnapshot = note ? { uid: props.uid, content: content.value } : null;
}

async function commitFootnote(remove = false) {
    if (!canEditImage.value) return;
    if (!remove && footnoteSource.value.trim() && !footnoteSourceUrl(footnoteSource.value.trim())) {
        footnoteError.value = 'Укажите полную HTTPS-ссылку на источник без логина и пароля.';
        return;
    }
    const uid = props.uid;
    const spot = footnoteSpot.value;
    let result = null;
    if (selectedFootnote.value) {
        if (footnoteSnapshot?.uid !== uid || footnoteSnapshot.content !== content.value) {
            footnoteError.value = 'Текст изменился. Выберите сноску заново.';
            return;
        }
        if (remove && !window.confirm('Удалить сноску и её отметки в тексте?')) return;
        result = changeDraftFootnote(
            content.value,
            selectedFootnote.value,
            footnoteText.value,
            footnoteSource.value,
            remove
        );
    } else if (spot?.uid === uid && spot.source === content.value && !remove) {
        result = insertDraftFootnote(
            content.value,
            spot.end,
            'note-' + crypto.randomUUID().replace(/-/g, ''),
            footnoteText.value,
            footnoteSource.value
        );
    }
    if (!result) {
        footnoteError.value = selectedFootnote.value
            ? 'Сноску нельзя изменить. Проверьте текст и выберите сноску заново.'
            : 'Поставьте курсор внутри обычного текста, не в ссылке или разметке.';
        return;
    }
    selectFootnote('');
    footnoteSpot.value = null;
    applyLocalContent(result.content);
    await nextTick();
    if (props.uid === uid && content.value === result.content) {
        editorBody.value?.focus({ preventScroll: true });
        editorBody.value?.setSelectionRange(result.caret, result.caret);
    }
}

async function insertImage(id, alt, caption, afterParagraph = false) {
    if (
        !canEditImage.value ||
        draftImageLimitReached(content.value) ||
        hasDraftImage(content.value, id)
    )
        return;
    const block = draftImageBlock(id, alt, caption);
    if (!block) return;
    if (!afterParagraph) {
        applyLocalContent(content.value + (content.value ? '\n\n' : '') + block);
        return;
    }
    const end = imageParagraphEnd.value;
    if (end === null) return;
    const uid = props.uid;
    const inserted = content.value.slice(0, end) + '\n\n' + block;
    const suffix = content.value.slice(end);
    const next = inserted + (suffix ? '\n\n' : '') + suffix;
    imageSpot.value = null;
    applyLocalContent(next);
    await nextTick();
    const input = editorBody.value;
    if (props.uid === uid && input && content.value === next) {
        input.focus();
        input.setSelectionRange(inserted.length, inserted.length);
    }
}

// These are the only parent-driven local HTML editing commands. Keep
// their content mutations in the visual undo chain; server loads still use
// direct assignment, which the editor treats as an authority boundary.
function applyLocalContent(next) {
    if (
        typeof next !== 'string' ||
        next === content.value ||
        sourceInvalid.value ||
        !authorized.value ||
        !hasPermission('write')
    )
        return;
    editorBody.value?.applyLocalTransaction(content.value, next);
    content.value = next;
}

function updateImageAlt(id, alt) {
    if (canEditImage.value) applyLocalContent(updateDraftImageAlt(content.value, id, alt));
}

function updateImageCaption(id, caption) {
    if (canEditImage.value) applyLocalContent(updateDraftImageCaption(content.value, id, caption));
}

function changeImagePair(id) {
    if (canEditImage.value) applyLocalContent(toggleDraftImagePair(content.value, id));
}

function removeImage(id) {
    if (canEditImage.value) applyLocalContent(removeDraftImage(content.value, id));
}

const status = computed(() => {
    if (createMode.value)
        return confirmedCreation.value
            ? 'Черновик сохранён'
            : creating.value
            ? 'Сохраняем черновик…'
            : creationUnknown.value
            ? 'Сохранение не подтверждено'
            : sourceInvalid.value
            ? 'Исправьте HTML перед сохранением'
            : 'Черновик не сохранён';
    if (publicationUnknown.value) return 'Результат публикации пока не подтверждён';
    if (restoring.value) return 'Восстанавливаем версию…';
    if (restoreUnknown.value) return 'Результат восстановления пока не подтверждён';
    if (saving.value) return 'Сохраняем черновик…';
    if (uncertainSave.value) return 'Сохранение не подтверждено';
    if (conflict.value !== null) return 'Сохранение не согласовано с сервером';
    if (rejectedCover.value) return 'Изменение обложки отклонено сервером';
    if (sourceInvalid.value) return 'Исправьте HTML перед сохранением';
    if (publicationState.value === 'archived') return 'Материал в архиве';
    if (publicationState.value === 'withdrawn' && !dirty.value)
        return 'Материал снят с публикации · рабочая версия ' + draft.value?.version;
    if (publicationState.value === 'published' && !dirty.value)
        return (
            'На сайте версия ' +
            publishedVersion.value +
            (draft.value?.version !== publishedVersion.value
                ? ' · черновик версии ' + draft.value?.version
                : '')
        );
    if (metadataDirty.value) return 'Есть несохранённые правки метаданных';
    if (dirty.value && autosavePaused.value) return 'Автосохранение приостановлено';
    return dirty.value
        ? 'Есть несохранённые изменения'
        : publicationNotice.value || 'Черновик сохранён · версия ' + draft.value?.version;
});

// Success is a brief notification, not a permanent working-area panel.
const ordinarySaved = text => /^Черновик сохранён · версия \d+$/.test(text);
const compactStatus = computed(() => (ordinarySaved(status.value) ? '' : status.value));
const showDraftAlerts = computed(
    () =>
        (createMode.value &&
            (categoryOutcomeUnknown.value ||
                categoryTitle.value.trim() ||
                categorySlug.value ||
                creationUnknown.value ||
                (!creationLocked.value &&
                    title.value.trim() &&
                    !slugPattern.test(createSlug.value)))) ||
        ((publicationUnknown.value || restoreUnknown.value) && authorized.value) ||
        conflict.value !== null
);
const saveToast = ref('');
let saveToastTimer = null,
    lastSaveToast = 0;
watch([status, () => draft.value?.publication_id], ([text, id], [previous, previousId]) => {
    if (!ordinarySaved(text) || !id || id !== previousId || text === previous) return;
    const now = Date.now();
    // Coalesce frequent automatic saves; do not generate a notification per pause.
    if (now - lastSaveToast < 12000) return;
    lastSaveToast = now;
    saveToast.value = text;
    window.clearTimeout(saveToastTimer);
    saveToastTimer = window.setTimeout(() => {
        saveToast.value = '';
    }, 4500);
});
watch(
    () => draft.value?.publication_id,
    () => {
        saveToast.value = '';
        lastSaveToast = 0;
        window.clearTimeout(saveToastTimer);
    }
);

async function request(
    path,
    method = 'GET',
    payload,
    signal = requests.signal,
    read = null,
    rawHeaders = null
) {
    const response = await fetch(path, {
        method,
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        signal,
        headers: rawHeaders || (payload ? { 'Content-Type': 'application/json' } : {}),
        body: rawHeaders ? payload : payload ? JSON.stringify(payload) : undefined
    });
    let body;
    try {
        if (read && response.status === 200) body = await read(response);
        else if (
            !read &&
            ([200, 201, 409].includes(response.status) ||
                (response.status === 404 && path.endsWith('/initial-status')))
        )
            body = await response.json();
    } catch (failure) {
        // A draft write may have committed even if its response body is unreadable.
        // Preserve the known HTTP status; don't reclassify a known rejection as success.
        if (method !== 'PUT' || path !== draftPath) throw failure;
    }
    return { status: response.status, body };
}

function updatePublicationState(result) {
    if (
        !result ||
        !Object.prototype.hasOwnProperty.call(materialStatusLabels, result.status) ||
        !Number.isSafeInteger(result.state_version) ||
        result.state_version < 0 ||
        (result.published_version !== null &&
            (!Number.isSafeInteger(result.published_version) ||
                result.published_version < 0 ||
                result.published_version > result.version))
    )
        return false;
    lifecycleAvailable.value = true;
    publicationState.value = result.status;
    publishedVersion.value = result.published_version;
    stateVersion.value = result.state_version;
    return true;
}

function accept(result) {
    editorBody.value?.resetHistory();
    sourceInvalid.value = false;
    updatePublicationState(result);
    uncertainSave.value = null;
    pendingCover.value = null;
    rejectedCover.value = false;
    draft.value = result;
    metadataReset.value++;
    metadataDirty.value = false;
    publicationNotice.value = '';
    title.value = result.title;
    content.value = result.content;
    conflict.value = null;
    serverDraft.value = null;
    autosavePaused.value = false;
}

function acceptNoteTransfer(result) {
    if (
        draft.value !== result.old ||
        title.value !== result.old.title ||
        content.value !== result.old.content ||
        metadataDirty.value ||
        sourceInvalid.value
    ) {
        conflict.value = result.draft.version;
        return;
    }
    accept(result.draft);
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
    draftRows.value = [];
    draftBefore.value = null;
    draftListLoaded.value = false;
    needsLogin.value = true;
    authorized.value = false;
    await nextTick();
    (useKey.value ? keyInput : loginInput).value?.focus();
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

function reconcileSave(current) {
    const submitted = uncertainSave.value;
    uncertainSave.value = null;
    if (draftWriteMatches(current, submitted, draft.value)) {
        // The server received our save. Keep edits made while it was in flight.
        if (title.value === submitted.title) title.value = current.title;
        if (content.value === submitted.content) content.value = current.content;
        pendingCover.value = remainingCoverIntent(pendingCover.value, submitted, current);
        draft.value = current;
        updatePublicationState(current);
        autosavePaused.value = false;
        return;
    }
    if (
        current.version === submitted.expected_version &&
        !draftDiffersFromServer(draft.value.title, draft.value.content, current, {
            id: draft.value.cover_asset_id || null
        })
    ) {
        // The write was not delivered. The pending cover (including removal) is
        // still dirty, so the next save resubmits it with any newer local text.
        draft.value = current;
        updatePublicationState(current);
        return;
    }
    conflict.value = current.version;
    serverDraft.value = current;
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
    updatePublicationState(current);
    publicationUnknown.value = false;
    restoreUnknown.value = false;
    needsLogin.value = false;
    authorized.value = true;
    if (uncertainSave.value) reconcileSave(current);
    else if (conflict.value !== null) {
        // A renewed session must not silently replace an unresolved local draft.
        conflict.value = current.version;
        serverDraft.value = current;
    } else if (!dirty.value && !metadataDirty.value) accept(current);
    else if (current.version !== draft.value.version) {
        conflict.value = current.version;
        serverDraft.value = current;
    }
}

async function openDraftList(
    before = null,
    status = materialStatus.value,
    category = materialCategory.value,
    global = allArticles.value
) {
    const query = new URLSearchParams({
        ...(global ? {} : { scope: 'direct' }),
        status,
        ...(category ? { category_id: category } : {}),
        ...(before === null ? {} : { before })
    });
    const unavailable = 'Не удалось загрузить список материалов.';
    const result = await request(materialListPath + '?' + query).catch(() => {
        throw new Error(unavailable);
    });
    if (result.status === 401) return askForKey();
    const rows = result.body?.items;
    const cursor = result.body?.next_before;
    if (
        result.status !== 200 ||
        !Array.isArray(rows) ||
        rows.length > 20 ||
        (cursor !== null && (typeof cursor !== 'string' || !cursor || cursor.length > 100)) ||
        (cursor !== null && (!rows.length || cursor === before)) ||
        rows.some(
            row =>
                typeof row?.publication_id !== 'string' ||
                !uidPattern.test(row.publication_id) ||
                typeof row.title !== 'string' ||
                (!global && row.category_id !== (category || null)) ||
                !Number.isSafeInteger(row.version) ||
                row.version < 0 ||
                typeof row.updated_at !== 'string' ||
                !Number.isFinite(Date.parse(row.updated_at)) ||
                !Object.prototype.hasOwnProperty.call(materialStatusLabels, row.status) ||
                (status !== 'all' && row.status !== status) ||
                (row.status === 'published' &&
                    (typeof row.slug !== 'string' ||
                        !row.slug ||
                        (row.category_slug !== null && typeof row.category_slug !== 'string')))
        )
    ) {
        throw new Error(unavailable);
    }

    const unique = new Map(
        (before === null ? [] : draftRows.value).map(row => [row.publication_id, row])
    );
    for (const row of rows) {
        if (!unique.has(row.publication_id)) unique.set(row.publication_id, row);
    }
    draftRows.value = [...unique.values()];
    if (before === null) {
        materialPageNotice.value = '';
        materialPageFailed.value = false;
    }
    materialStatus.value = status;
    materialCategory.value = category;
    allArticles.value = global;
    draftBefore.value = cursor;
    draftListLoaded.value = true;
    needsLogin.value = false;
    authorized.value = true;
}

async function loadCategories() {
    if (!authorized.value || !capability.value || categoriesLoading.value) return;
    const generation = ++categoryRequestGeneration;
    const snapshot = capability.value;
    categoriesLoading.value = true;
    categoriesError.value = '';
    try {
        const response = hasPermission('category')
            ? await request('/api/editor/categories')
            : await PublicContentService.getCategories();
        if (
            requests.signal.aborted ||
            !authorized.value ||
            snapshot !== capability.value ||
            generation !== categoryRequestGeneration
        )
            return;
        if (hasPermission('category') && response.status === 401) return askForKey();
        const items = hasPermission('category')
            ? response.status === 200
                ? response.body?.items
                : null
            : response.data?.items;
        if (
            !Array.isArray(items) ||
            items.some(
                row =>
                    typeof row?.id !== 'string' ||
                    !uidPattern.test(row.id) ||
                    typeof row.title !== 'string' ||
                    (row.parent_id !== null &&
                        (typeof row.parent_id !== 'string' || !uidPattern.test(row.parent_id)))
            )
        )
            throw new Error('Invalid category list');

        categoryOptions.value = catalogCategoryOptions(items);
        // Keep a selected category if the server has not confirmed it. The form
        // blocks submission rather than silently moving a draft to another rubric.
        categoryRejected.value = false;
        return items;
    } catch {
        if (
            requests.signal.aborted ||
            !authorized.value ||
            snapshot !== capability.value ||
            generation !== categoryRequestGeneration
        )
            return;
        categoryOptions.value = [];
        categoriesError.value =
            'Рубрики недоступны. Повторите загрузку или явно выберите «Без категории».';
    } finally {
        if (generation === categoryRequestGeneration) categoriesLoading.value = false;
    }
}

watch([authorized, capability], ([value, verified]) => {
    categoryRequestGeneration++;
    categoriesLoading.value = false;
    categoryOptions.value = [];
    collapsedCatalogBranches.value = [];
    categoriesError.value = '';
    if (value && verified) loadCategories();
});

async function toggleCategoryForm() {
    if (busy.value) return;
    categoryFormOpen.value = !categoryFormOpen.value;
    await nextTick();
    (categoryFormOpen.value ? categoryTitleInput.value : categoryOpen.value)?.focus();
}

function acceptCategory(row) {
    if (!categoryOptions.value.some(option => option.id === row.id)) {
        const parent = categoryOptions.value.find(option => option.id === row.parent_id);
        const label = parent ? parent.label + ' › ' + row.title : row.title;
        const depth = parent ? parent.depth + 1 : 0;
        categoryOptions.value = [
            ...categoryOptions.value,
            {
                id: row.id,
                title: row.title,
                parentId: row.parent_id || null,
                visible: true,
                depth,
                label
            }
        ].sort((a, b) => a.label.localeCompare(b.label, 'ru'));
    }
    createCategory.value = row.id;
    categoryTitle.value = '';
    categorySlug.value = '';
    categoryParent.value = '';
    categoryOutcomeUnknown.value = null;
    categoryFormOpen.value = false;
    categoryNotice.value = 'Рубрика создана и выбрана для нового черновика.';
}

async function submitCategory() {
    if (!listMode || !authorized.value || !categoryFormOpen.value || !canCreateCategory.value)
        return;
    let selected = false;
    await execute(async () => {
        categoryError.value = '';
        const payload = {
            title: categoryTitle.value.trim(),
            slug: categorySlug.value,
            parent_id: categoryParent.value || null
        };
        let result;
        try {
            result = await request('/api/editor/categories', 'POST', payload);
        } catch {
            if (!requests.signal.aborted) categoryOutcomeUnknown.value = payload;
            return;
        }
        if (result.status === 401) return askForKey();
        if (result.status === 409) {
            categoryError.value =
                result.body?.detail === 'Достигнут предел числа рубрик'
                    ? 'Достигнут предел числа рубрик.'
                    : 'Этот адрес рубрики уже занят. Выберите другой.';
        } else if (result.status === 422) {
            categoryError.value = 'Проверьте название, адрес и родительскую рубрику.';
        } else if (result.status === 403 || result.status === 413) {
            categoryError.value = 'Сервер отклонил создание рубрики.';
        } else if (
            result.status !== 201 ||
            typeof result.body?.id !== 'string' ||
            !uidPattern.test(result.body.id) ||
            result.body.slug !== payload.slug ||
            result.body.title !== payload.title ||
            result.body.parent_id !== payload.parent_id
        ) {
            categoryOutcomeUnknown.value = payload;
        } else {
            acceptCategory(result.body);
            selected = true;
        }
    });
    if (selected) {
        await nextTick();
        categorySelect.value?.focus();
    }
}

async function checkCategoryOutcome() {
    if (busy.value || !authorized.value || !categoryOutcomeUnknown.value) return;
    let selected = false;
    await execute(async () => {
        categoryError.value = '';
        const pending = categoryOutcomeUnknown.value;
        const items = await loadCategories();
        if (!items) {
            categoryError.value = 'Не удалось прочитать список. Проверьте рубрики ещё раз.';
            return;
        }
        const found = items.find(row => row.slug === pending.slug);
        categoryOutcomeUnknown.value = null;
        if (found && found.title === pending.title && found.parent_id === pending.parent_id) {
            acceptCategory(found);
            selected = true;
        } else {
            categoryError.value = found
                ? 'Этот адрес занят другой рубрикой.'
                : 'Рубрика не найдена. Можно повторить создание.';
        }
    });
    if (selected) {
        await nextTick();
        categorySelect.value?.focus();
    }
}

async function checkPublication() {
    if (lifecycleAvailable.value) {
        await openDraft();
        return;
    }
    const uid = props.uid.toLowerCase();
    const query = new URLSearchParams({ publication_id: uid });
    const unavailable = 'Не удалось подтвердить публикацию. Повторите проверку позже.';
    const result = await request(materialListPath + '?' + query).catch(() => {
        throw new Error(unavailable);
    });
    if (result.status === 401) return askForKey();
    const row = result.body?.items?.[0];
    if (
        result.status !== 200 ||
        result.body?.items?.length !== 1 ||
        result.body.next_before !== null ||
        row?.publication_id !== uid ||
        !Number.isSafeInteger(row?.version) ||
        row.version < 0 ||
        !['published', 'draft'].includes(row.status)
    )
        throw new Error(unavailable);
    if (row.status === 'published') {
        publishedVersion.value = row.version;
        publicationUnknown.value = false;
    } else {
        await openDraft();
        if (publicationUnknown.value) return;
        publicationNotice.value = 'Материал пока не опубликован. Черновик доступен для работы.';
    }
    await nextTick();
    (draftStatus.value || previewToggle.value)?.focus({ preventScroll: true });
}

const openWorkspace = listMode
    ? openDraftList
    : () => (publicationUnknown.value ? checkPublication() : openDraft());
const refresh = () => execute(openWorkspace);
const loadMoreDrafts = event => {
    const trigger = event.currentTarget;
    if (busy.value || draftBefore.value === null) return;
    return execute(async () => {
        const previousCount = draftRows.value.length;
        let moveFocus = document.activeElement === trigger;
        const cancelFocusMove = focusEvent => {
            if (focusEvent.target !== trigger) moveFocus = false;
        };
        // Не перехватываем фокус, если во время запроса пользователь ушёл с кнопки.
        document.addEventListener('focusin', cancelFocusMove);
        materialPageLoading.value = true;
        materialPageFailed.value = false;
        materialPageNotice.value = '';
        try {
            await openDraftList(draftBefore.value);
        } catch (failure) {
            materialPageFailed.value = true;
            throw failure;
        } finally {
            document.removeEventListener('focusin', cancelFocusMove);
            materialPageLoading.value = false;
        }
        if (!authorized.value) return;
        const added = draftRows.value.length - previousCount;
        materialPageNotice.value =
            added > 0
                ? `Добавлено материалов: ${added}.`
                : 'На этой странице нет новых материалов.';
        if (!moveFocus) return;
        await nextTick();
        if (
            document.activeElement !== trigger &&
            (trigger.isConnected || document.activeElement !== document.body)
        )
            return;
        const row = materialList.value?.children.item(previousCount);
        if (row) (row.querySelector('a') || row).focus();
    });
};
const applyMaterialFilters = (status, category, global = false) => {
    if (
        busy.value ||
        (status === materialStatus.value &&
            category === materialCategory.value &&
            global === allArticles.value)
    )
        return;
    const query = {
        ...(status === 'all' ? {} : { status }),
        ...(global ? { view: 'all-articles' } : category ? { category } : {})
    };
    return category === materialCategory.value && global === allArticles.value
        ? router.replace({ query })
        : router.push({ query });
};
const filterMaterials = status =>
    applyMaterialFilters(status, materialCategory.value, allArticles.value);
const filterMaterialCategory = category => applyMaterialFilters(materialStatus.value, category);
const filterAllArticles = () => applyMaterialFilters(materialStatus.value, '', true);
async function syncCatalogRoute(to) {
    const status = materialFilters.some(item => item.value === to.query.status)
        ? to.query.status
        : 'all';
    const global = to.query.view === 'all-articles';
    const category =
        !global && typeof to.query.category === 'string' && uidPattern.test(to.query.category)
            ? to.query.category.toLowerCase()
            : '';
    if (
        status === materialStatus.value &&
        category === materialCategory.value &&
        global === allArticles.value
    )
        return true;
    if (busy.value || !authorized.value) return false;
    const moved = category !== materialCategory.value || global !== allArticles.value;
    await execute(() => openDraftList(null, status, category, global));
    if (
        !authorized.value ||
        error.value ||
        materialStatus.value !== status ||
        materialCategory.value !== category ||
        allArticles.value !== global
    )
        return false;
    if (moved) {
        await nextTick();
        catalogHeading.value?.focus({ preventScroll: true });
    }
    return true;
}
async function openConfirmedCreation() {
    if (!confirmedCreation.value) return;
    await router.replace({
        name: 'editor-draft',
        params: { uid: confirmedCreation.value },
        query: materialQuery.value
    });
}
function currentCreation(actor, submitted) {
    return (
        !requests.signal.aborted &&
        createMode.value &&
        authorized.value &&
        actor === creationOwner.value &&
        capability.value?.uid === actor &&
        creationAttempt.value === submitted &&
        creationUid.value === submitted.uid
    );
}

function uncertainCreation() {
    creationUnknown.value = true;
    creationPreviouslyUnknown.value = true;
}

// The browser session or its grants can change while a response is pending.
async function verifyCreationActor(actor, submitted) {
    const result = await request('/api/editor/me').catch(() => null);
    if (!currentCreation(actor, submitted) || !result) return false;
    if (result.status === 401) {
        await askForKey();
        return false;
    }
    if (result.status === 403) {
        await loadCapability();
        return false;
    }
    if (result.status !== 200 || !Array.isArray(result.body?.permissions)) return false;
    // Do not reload registries unnecessarily if the identity/grants are unchanged.
    if (
        capability.value.uid !== result.body.uid ||
        capability.value.role !== result.body.role ||
        JSON.stringify(capability.value.permissions) !== JSON.stringify(result.body.permissions)
    )
        capability.value = result.body;
    return currentCreation(actor, submitted);
}

// The authenticated status endpoint compares the original request identity and
// owner server-side. The normal draft GET contains neither ownership proof nor
// the original request metadata; never infer identity/absence from a generic 409.
async function reconcileCreation(actor, submitted) {
    uncertainCreation();
    creationVerification.value = creationVerifyNotice;
    const result = await request(
        draftListPath + '/' + encodeURIComponent(submitted.uid) + '/initial-status',
        'POST',
        submitted
    ).catch(() => null);
    if (!currentCreation(actor, submitted) || !result) return;
    if (result.status === 401) {
        await askForKey();
        return;
    }
    if (result.status === 403) {
        await loadCapability();
        return;
    }
    if (result.status === 409) {
        creationVerification.value =
            'Черновик отличается от первого сохранения или недоступен. Правки остались в форме. Проверьте сохранение ещё раз; новый материал не будет создан.';
        return;
    }
    const absent = result.status === 404 && result.body?.code === 'draft_creation_absent';
    if (!absent && !confirmedInitialDraft(result.status, result.body, submitted)) return;

    if (!(await verifyCreationActor(actor, submitted))) return;

    if (absent) {
        // This is an absence at the time of the check, not a reservation. The
        // next write must use the SAME UUID; a late commit cannot be overwritten.
        creationAttempt.value = null;
        creationUnknown.value = false;
        creationVerification.value = '';
        await loadCategories();
        if (createMode.value && capability.value?.uid === actor) {
            throw new Error(
                'Черновик не найден. Исправьте адрес, рубрику или другие сведения и сохраните снова. Введённые правки остались в форме.'
            );
        }
        return;
    }
    confirmedCreation.value = submitted.uid;
    creationUnknown.value = false;
    creationVerification.value = '';
    await openConfirmedCreation();
}

const createDraft = () =>
    execute(async () => {
        if (!createMode.value || !canCreate.value) return;
        if (confirmedCreation.value) return openConfirmedCreation();
        const actor = capability.value.uid;
        if (actor !== creationOwner.value) return;
        if (!creationAttempt.value) {
            const metadata = metadataPanel.value?.initialMetadata();
            creationAttempt.value = initialDraftPayload({
                uid: creationUid.value,
                title: title.value,
                slug: createSlug.value,
                content: content.value,
                categoryId: createCategory.value,
                metadata
            });
        }
        const submitted = creationAttempt.value;
        const previousUnknown = creationPreviouslyUnknown.value;
        creating.value = true;
        try {
            if (creationVerification.value) return await reconcileCreation(actor, submitted);
            let result;
            try {
                result = await request(draftListPath, 'POST', submitted);
            } catch {
                if (!requests.signal.aborted) uncertainCreation();
                return;
            }
            if (requests.signal.aborted) return;
            if (!currentCreation(actor, submitted)) {
                uncertainCreation();
                return;
            }
            if (result.status === 401) {
                if (!previousUnknown) creationAttempt.value = null;
                else {
                    uncertainCreation();
                    creationVerification.value = creationVerifyNotice;
                }
                await askForKey();
                throw new Error(
                    'Сессия истекла. Войдите в исходную учётную запись: правки остались в форме.'
                );
            }
            if ([403, 409, 413, 422].includes(result.status)) {
                if (previousUnknown) {
                    if (result.status === 403) {
                        uncertainCreation();
                        creationVerification.value = creationVerifyNotice;
                        await loadCapability();
                        return;
                    }
                    return await reconcileCreation(actor, submitted);
                }
                creationAttempt.value = null;
                if (result.status === 403) await loadCapability();
                if (result.status === 409)
                    throw new Error(
                        'Не удалось подтвердить создание черновика. Проверьте короткий адрес и повторите.'
                    );
                if (result.status === 422)
                    throw new Error(
                        'Проверьте заголовок, адрес, текст и сведения. Правки остались в форме.'
                    );
                throw new Error('Сервер отклонил сохранение. Правки остались в форме.');
            }
            if (!confirmedInitialDraft(result.status, result.body, submitted)) {
                uncertainCreation();
                return;
            }
            uncertainCreation();
            creationVerification.value = creationVerifyNotice;
            if (!(await verifyCreationActor(actor, submitted))) return;
            confirmedCreation.value = submitted.uid;
            creationUnknown.value = false;
            creationVerification.value = '';
            await openConfirmedCreation();
        } finally {
            creating.value = false;
        }
    });

async function toggleLoginMode() {
    useKey.value = !useKey.value;
    password.value = key.value = '';
    error.value = '';
    await nextTick();
    (useKey.value ? keyInput : loginInput).value?.focus();
}

async function previewPhone() {
    const result = await request(sessionPath + '/qr/preview', 'POST', { id: qrPhoneId.value });
    if (result.status === 401) return askForKey();
    if (result.status === 410) {
        needsLogin.value = false;
        qrPhoneCode.value = '';
        return;
    }
    if (result.status !== 200 || !/^[0-9]{6}$/.test(result.body?.code || '')) {
        throw new Error('Не удалось открыть подтверждение. Отсканируйте новый QR.');
    }
    needsLogin.value = false;
    qrPhoneCode.value = result.body.code;
}

const approvePhone = () =>
    execute(async () => {
        const result = await request(sessionPath + '/qr/approve', 'POST', { id: qrPhoneId.value });
        if (result.status === 401) return askForKey();
        if (result.status === 410) {
            qrPhoneCode.value = '';
            return;
        }
        if (result.status !== 204) throw new Error('Не удалось подтвердить вход.');
        qrApproved.value = true;
    });

function leaveQrPhone() {
    qrPhoneId.value = '';
    qrApproved.value = false;
    qrPhoneCode.value = '';
    refresh();
}

function cancelDesktopQr() {
    clearTimeout(qrTimer);
    qrPoll?.abort();
    qrPoll = null;
    qrDesktop.value = null;
}

const startDesktopQr = () =>
    execute(async () => {
        cancelDesktopQr();
        const result = await request(sessionPath + '/qr', 'POST', {});
        const qr = result.body;
        if (
            result.status !== 201 ||
            !uidPattern.test(qr?.id || '') ||
            !/^[0-9]{6}$/.test(qr?.code || '') ||
            !/^data:image\/svg\+xml;base64,[A-Za-z0-9+/]+=*$/.test(qr?.image || '') ||
            !Number.isInteger(qr?.seconds) ||
            qr.seconds < 1 ||
            qr.seconds > 180
        ) {
            throw new Error('QR-вход сейчас недоступен. Можно войти по логину и паролю.');
        }
        qrDesktop.value = qr;
        const controller = new AbortController();
        qrPoll = controller;
        const expires = performance.now() + qr.seconds * 1000;
        async function poll() {
            if (controller.signal.aborted) return;
            if (performance.now() >= expires) {
                cancelDesktopQr();
                error.value = 'Срок действия QR истёк. Откройте новый код.';
                return;
            }
            try {
                const state = await request(
                    sessionPath + '/qr/finish',
                    'POST',
                    { id: qr.id },
                    controller.signal
                );
                if (controller.signal.aborted) return;
                if (state.status === 204) {
                    cancelDesktopQr();
                    await execute(openWorkspace);
                } else if ([202, 429, 503].includes(state.status)) {
                    qrTimer = setTimeout(poll, 2200);
                } else {
                    cancelDesktopQr();
                    error.value = 'Запрос QR больше недоступен. Откройте новый код.';
                }
            } catch {
                if (!controller.signal.aborted) qrTimer = setTimeout(poll, 3000);
            }
        }
        qrTimer = setTimeout(poll, 1500);
    });

const login = () =>
    execute(async () => {
        cancelDesktopQr();
        const credential = useKey.value
            ? { access_key: key.value.trim() }
            : { login: loginName.value.trim(), password: password.value };
        key.value = password.value = '';
        const result = await request(
            useKey.value ? sessionPath : sessionPath + '/password',
            'POST',
            credential
        );
        if (result.status !== 204) {
            throw new Error(
                result.status === 401
                    ? useKey.value
                        ? 'Ключ редактора недействителен.'
                        : 'Неверный логин или пароль.'
                    : result.status === 429
                    ? 'Слишком много попыток. Попробуйте позже.'
                    : 'Не удалось войти в редакцию.'
            );
        }
        needsLogin.value = false;
        if (qrPhoneId.value) return previewPhone();
        authorized.value = true;
        await openWorkspace();
    });

function cancelRejectedCover() {
    if (!canResolveRejectedCover.value) return;
    pendingCover.value = null;
    rejectedCover.value = false;
    error.value = '';
    // Keep local text/title untouched and require an explicit save for any
    // remaining edits. The known rejection never advanced the version.
    autosavePaused.value = true;
}

function changeCover(id) {
    if (!canChangeCover.value || !hasPermission('media_write')) return;
    if (canResolveRejectedCover.value) {
        if ((draft.value.cover_asset_id || null) === id) return cancelRejectedCover();
        if (pendingCover.value.id === id) return;
        // A replacement/removal is an explicit new intent. Wait for Save,
        // which sends the latest local text and the same optimistic version.
        pendingCover.value = { id };
        rejectedCover.value = false;
        error.value = '';
        autosavePaused.value = true;
        return;
    }
    if ((draft.value.cover_asset_id || null) === id) return;
    pendingCover.value = { id };
    return execute(() =>
        writeDraft(draftSavePayload(draft.value, title.value, content.value, pendingCover.value))
    );
}
const save = () =>
    execute(async () => {
        if (!canSave.value) return;
        if (uncertainSave.value) {
            const result = await request(draftPath).catch(() => {
                throw new Error('Не удалось проверить сохранение. Правки остались в форме.');
            });
            if (result.status === 401) return askForKey();
            if (result.status !== 200) {
                throw new Error('Не удалось проверить сохранение. Правки остались в форме.');
            }
            reconcileSave(readResult(result));
            if (!canSave.value) return;
        }
        return writeDraft(
            draftSavePayload(draft.value, title.value, content.value, pendingCover.value)
        );
    });

class UnconfirmedDraftWrite extends Error {}

async function writeDraft(submitted, restore = false) {
    saving.value = true;
    restoring.value = restore;
    if (restore) restoreUnknown.value = true;
    try {
        const result = await request(draftPath, 'PUT', submitted);
        if (result.status === 401) {
            if (restore) restoreUnknown.value = false;
            await askForKey();
            throw new Error(
                restore
                    ? 'Сессия истекла. Войдите снова перед восстановлением.'
                    : 'Сессия истекла. Войдите снова: правки остались в форме.'
            );
        }
        if (result.status === 409 && Number.isInteger(result.body?.current_version)) {
            if (restore) restoreUnknown.value = false;
            conflict.value = result.body.current_version;
            return;
        }
        if (restore) {
            if (
                result.status !== 200 ||
                result.body?.version !== submitted.expected_version + 1 ||
                result.body?.title !== submitted.title ||
                result.body?.content !== submitted.content ||
                (Object.hasOwn(submitted, 'cover_asset_id') &&
                    (result.body?.cover_asset_id || null) !== submitted.cover_asset_id)
            )
                throw new Error('Восстановление не подтверждено.');
            const current = readResult(result);
            accept(current);
            restoreUnknown.value = false;
            closeHistory();
            await nextTick();
            historyToggle.value?.focus();
            return;
        }
        if (
            result.status === 422 &&
            pendingCover.value !== null &&
            Object.hasOwn(submitted, 'cover_asset_id') &&
            pendingCover.value.id === submitted.cover_asset_id
        ) {
            // HTTP 422 is a completed validation rejection, unlike a lost or
            // malformed response. The transaction did not apply this intent.
            rejectedCover.value = true;
            autosavePaused.value = true;
            return;
        }
        if (result.status === 503) {
            throw new Error(
                'Черновики временно недоступны. Правки остались в форме. Повторите сохранение позже.'
            );
        }
        if (result.status < 200 || result.status >= 300) {
            throw new Error(
                'Черновик не сохранён. Проверьте заголовок и объём текста, затем повторите.'
            );
        }
        let current;
        try {
            current = readResult(result);
        } catch {
            throw new UnconfirmedDraftWrite();
        }
        if (result.status !== 200 || !draftWriteMatches(current, submitted, draft.value))
            throw new UnconfirmedDraftWrite();
        // Не теряем текст, введённый в процессе сохранения.
        const titleUnchanged = title.value === submitted.title;
        const textUnchanged = content.value === submitted.content;
        pendingCover.value = remainingCoverIntent(pendingCover.value, submitted, current);
        draft.value = current;
        updatePublicationState(current);
        if (titleUnchanged) title.value = current.title;
        if (textUnchanged) content.value = current.content;
        autosavePaused.value = false;
    } catch (failure) {
        if (restore && restoreUnknown.value)
            throw new Error(
                'Результат восстановления не подтверждён. Проверьте состояние черновика.'
            );
        if (!restore) {
            autosavePaused.value = true;
            if (failure instanceof TypeError || failure instanceof UnconfirmedDraftWrite) {
                uncertainSave.value = submitted;
                throw new Error('Нет подтверждения сохранения. Правки остались в форме.');
            }
        }
        throw failure;
    } finally {
        restoring.value = false;
        saving.value = false;
    }
}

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
    const includeImages = publicationImageCount.value > 0;
    const message = 'Опубликовать сохранённую версию ' + version + '? Материал станет публичным.';
    const accepted = window.confirm(
        includeImages ? message + ' Копии изображений будут видны в статье.' : message
    );
    approvedImageVersion.value = null;
    if (!accepted) return;
    return execute(async () => {
        publishing.value = true;
        publicationUnknown.value = true;
        try {
            const result = await request(draftPath + '/publish', 'POST', {
                expected_version: version,
                ...(lifecycleAvailable.value ? { expected_state_version: stateVersion.value } : {}),
                ...(includeImages ? { include_images: true } : {})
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
            if (result.status === 409) {
                publicationUnknown.value = false;
                throw new Error(
                    result.body?.detail ||
                        'Редакционное решение изменилось. Обновите состояние проверки.'
                );
            }
            if (
                result.status !== 200 ||
                result.body?.publication_id !== props.uid.toLowerCase() ||
                result.body?.version !== version
            )
                throw new Error('Исход публикации не подтверждён. Проверьте состояние черновика.');
            if (!updatePublicationState(result.body)) {
                if (lifecycleAvailable.value)
                    throw new Error('Состояние публикации не подтверждено');
                publishedVersion.value = version;
                publicationState.value = 'published';
            }
            publicationUnknown.value = false;
            publicationHistory.value = null;
        } catch (failure) {
            if (publicationUnknown.value)
                throw new Error('Исход публикации не подтверждён. Нажмите «Проверить публикацию».');
            throw failure;
        } finally {
            publishing.value = false;
        }
    });
}

const canChangeLifecycle = computed(
    () =>
        lifecycleAvailable.value &&
        hasPermission('publish') &&
        authorized.value &&
        draft.value !== null &&
        !busy.value &&
        !mayLoseDraft.value &&
        !publicationUnknown.value &&
        !restoreUnknown.value &&
        !publishing.value
);

const metadataCanSave = computed(
    () =>
        lifecycleAvailable.value &&
        authorized.value &&
        draft.value !== null &&
        !busy.value &&
        !dirty.value &&
        uncertainSave.value === null &&
        !saving.value &&
        !restoring.value &&
        conflict.value === null &&
        !editorLocked.value &&
        !publicationUnknown.value &&
        !restoreUnknown.value &&
        !publishing.value &&
        !flowEditing.value &&
        !articleBlockEditing.value
);
function saveMetadata(metadata) {
    if (
        metadataRequestBytes(draft.value.version, stateVersion.value, metadata) > MAX_METADATA_BYTES
    ) {
        error.value =
            'Метаданные превышают лимит 256 КиБ в UTF-8. Введённые данные остались в форме.';
        return;
    }
    return changeLifecycle('metadata', null, null, null, metadata);
}

function changeLifecycle(
    operation,
    version = null,
    categoryId = null,
    selectElement = null,
    metadata = null
) {
    if (operation === 'metadata' ? !metadataCanSave.value : !canChangeLifecycle.value) return;
    const messages = {
        metadata:
            'Сохранить метаданные новой рабочей версии? На сайте они изменятся только после публикации.',
        withdraw: 'Снять материал с публикации?',
        archive: 'Переместить материал в архив? Он станет недоступен читателям.',
        unarchive: 'Вернуть материал из архива без публикации?',
        category:
            'Изменить рубрику рабочего черновика? На сайте рубрика изменится только после публикации.',
        restore_version:
            'Восстановить опубликованную версию ' +
            version +
            ' в рабочий черновик? На сайте ничего не изменится.'
    };
    if (!window.confirm(messages[operation])) {
        if (selectElement) selectElement.value = draft.value?.category_id ?? '';
        return;
    }
    return execute(async () => {
        publicationUnknown.value = true;
        try {
            const result = await request(
                draftPath + '/lifecycle',
                'POST',
                operation === 'metadata'
                    ? metadataLifecyclePayload(draft.value.version, stateVersion.value, metadata)
                    : {
                          operation,
                          expected_version: draft.value.version,
                          expected_state_version: stateVersion.value,
                          ...(version !== null ? { version } : {}),
                          ...(operation === 'category' ? { category_id: categoryId } : {})
                      }
            );
            if (result.status === 401) {
                publicationUnknown.value = false;
                return askForKey();
            }
            if (result.status === 409) {
                publicationUnknown.value = false;
                conflict.value = result.body?.current_version ?? draft.value.version;
                return;
            }
            if (operation === 'metadata' && [413, 422].includes(result.status)) {
                publicationUnknown.value = false;
                error.value =
                    result.status === 413
                        ? 'Метаданные не сохранены: превышен лимит 256 КиБ в UTF-8. Сократите объём. Введённые данные остались в форме.'
                        : 'Метаданные не сохранены. Проверьте поля и порядок записей.';
                return;
            }
            if (result.status !== 200)
                throw new Error('Не удалось подтвердить изменение состояния. Проверьте материал.');
            const current = readResult(result);
            if (!updatePublicationState(current))
                throw new Error('Не удалось подтвердить изменение состояния');
            accept(current);
            publicationUnknown.value = false;
            publicationHistory.value = null;
            closeHistory();
        } catch {
            throw new Error('Исход операции не подтверждён. Нажмите «Проверить публикацию».');
        }
    });
}

function loadPublishedHistory(more = false) {
    if (!lifecycleAvailable.value || publicationHistoryLoading.value) return;
    return execute(async () => {
        publicationHistoryLoading.value = true;
        try {
            const result = await request(
                draftPath +
                    '/published-revisions' +
                    (more && publicationHistoryBefore.value !== null
                        ? '?before=' + encodeURIComponent(publicationHistoryBefore.value)
                        : '')
            );
            if (result.status === 401) return askForKey();
            if (
                result.status !== 200 ||
                result.body?.publication_id !== props.uid.toLowerCase() ||
                !Array.isArray(result.body?.items)
            )
                throw new Error('История публикаций недоступна');
            publicationHistory.value = [
                ...(more ? publicationHistory.value || [] : []),
                ...result.body.items
            ];
            publicationHistoryBefore.value = result.body.next_before;
        } finally {
            publicationHistoryLoading.value = false;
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
    if (
        serverDraft.value &&
        (!mayLoseDraft.value || window.confirm('Отбросить несохранённые изменения?'))
    )
        accept(serverDraft.value);
}

const logout = () =>
    execute(async () => {
        if (
            mayLoseDraft.value ||
            creationDirty.value ||
            creationUnknown.value ||
            categoryOutcomeUnknown.value
        )
            return;
        const result = await request(sessionPath, 'DELETE');
        if (result.status !== 204) throw new Error('Не удалось завершить сеанс.');
        uncertainSave.value = null;
        pendingCover.value = null;
        rejectedCover.value = false;
        draft.value = null;
        publishedVersion.value = null;
        publicationState.value = 'draft';
        lifecycleAvailable.value = false;
        editorialWorkflow.value = null;
        stateVersion.value = 0;
        publicationHistory.value = null;
        publicationUnknown.value = false;
        restoreUnknown.value = false;
        title.value = '';
        content.value = '';
        metadataReset.value++;
        metadataDirty.value = false;
        resetCreation();
        serverDraft.value = null;
        conflict.value = null;
        await askForKey();
    });

const previewOpen = ref(false);
const beforePreviewTab = ref('content');
const previewToggle = ref(null);
const previewHeading = ref(null);
const preview = ref(null);
const previewContent = ref(null);
const previewSections = ref([]);
watch(
    [previewContent, () => preview.value?.html],
    () => {
        const seen = new Set();
        previewSections.value = (previewContent.value?.buildToc() || []).filter(section => {
            if (seen.has(section.id)) return false;
            seen.add(section.id);
            return true;
        });
    },
    { flush: 'post' }
);
const previewLoading = ref(false);
const previewStale = ref(false);
const previewError = ref(false);
let previewRequest;

function closePreview() {
    previewRequest?.abort();
    previewRequest = undefined;
    previewOpen.value = previewLoading.value = previewStale.value = previewError.value = false;
    preview.value = null;
}

function dismissPreview() {
    activeTab.value = beforePreviewTab.value;
    closePreview();
    previewToggle.value?.focus();
}

async function togglePreview() {
    if (previewOpen.value && activeTab.value === 'preview') return dismissPreview();
    if (previewOpen.value) {
        activeTab.value = 'preview';
        return;
    }
    if (!canUseSavedVersion.value) return;
    beforePreviewTab.value = activeTab.value;
    previewOpen.value = true;
    activeTab.value = 'preview';
    const pending = loadPreview();
    await nextTick();
    previewHeading.value?.focus();
    return pending;
}

async function refreshForPreview() {
    closePreview();
    await refresh();
    previewToggle.value?.focus();
}

async function loadPreview() {
    if (!previewOpen.value || !canUseSavedVersion.value || previewLoading.value) return;
    const expectedVersion = draft.value.version;
    const { signal } = (previewRequest = new AbortController());
    previewLoading.value = true;
    previewStale.value = previewError.value = false;
    preview.value = null;
    try {
        const { status, body } = await request(
            draftPath + '?view=preview',
            'GET',
            undefined,
            signal
        );
        if (signal.aborted || !canUseSavedVersion.value || draft.value?.version !== expectedVersion)
            return;
        if (status === 401) return askForKey();
        if (status === 409) {
            previewStale.value = true;
            return;
        }
        if (
            status !== 200 ||
            body?.publication_id !== props.uid.toLowerCase() ||
            !Number.isSafeInteger(body.version) ||
            body.version < 0 ||
            typeof body.title !== 'string' ||
            typeof body.html !== 'string'
        ) {
            throw new Error('Предпросмотр недоступен.');
        }
        if (body.version !== expectedVersion) {
            previewStale.value = true;
            return;
        }
        preview.value = body;
    } catch {
        if (!signal.aborted) previewError.value = true;
    } finally {
        if (!signal.aborted) previewLoading.value = false;
    }
}

watch([canUseSavedVersion, () => draft.value?.version], closePreview, { flush: 'sync' });

const historyOpen = ref(false);
const historyToggle = ref(null);
const historyMore = ref(null);
const historyList = ref(null);
const historyRows = ref([]);
const historyBefore = ref(null);
const historyLoaded = ref(false);
const historyLoading = ref(false);
const historyError = ref(false);
const selectedVersion = ref(null);
const revision = ref(null);
const revisionLoading = ref(false);
const revisionError = ref(false);
const historyPath = draftPath + '/revisions';
const canReadHistory = computed(
    () =>
        authorized.value &&
        draft.value !== null &&
        !publishing.value &&
        !editorLocked.value &&
        !publicationUnknown.value
);
const canRestore = computed(
    () =>
        canReadHistory.value &&
        canUseSavedVersion.value &&
        revision.value !== null &&
        revision.value.version < draft.value.version &&
        (revision.value.title !== draft.value.title ||
            revision.value.content !== draft.value.content ||
            JSON.stringify(revision.value.metadata) !== JSON.stringify(draft.value.metadata) ||
            (hasPermission('media_write') &&
                (revision.value.cover_asset_id || null) !== (draft.value.cover_asset_id || null)))
);

function restoreRevision() {
    if (!canRestore.value) return;
    const source = revision.value;
    const currentVersion = draft.value.version;
    if (
        !window.confirm(
            'Восстановить версию ' +
                source.version +
                ' как новую версию черновика? Текущая версия останется в истории.'
        )
    )
        return;
    return execute(() =>
        writeDraft(
            {
                expected_version: currentVersion,
                title: source.title,
                content: source.content,
                ...(source.metadata !== undefined
                    ? { restore_metadata_version: source.version }
                    : {}),
                ...(hasPermission('media_write')
                    ? { cover_asset_id: source.cover_asset_id || null }
                    : {})
            },
            true
        )
    );
}

const versionDate = new Intl.DateTimeFormat('ru-RU', { dateStyle: 'medium', timeStyle: 'short' });
const formatDate = value => versionDate.format(new Date(value));
let listRequest;
let revisionRequest;

function closeHistory() {
    listRequest?.abort();
    revisionRequest?.abort();
    historyOpen.value = false;
    historyRows.value = [];
    historyBefore.value = null;
    historyLoaded.value = historyLoading.value = historyError.value = false;
    selectedVersion.value = revision.value = null;
    revisionLoading.value = revisionError.value = false;
}

function toggleHistory() {
    if (historyOpen.value) return closeHistory();
    historyOpen.value = true;
    return loadHistory();
}

function validVersion(item, upper) {
    return (
        Number.isSafeInteger(item?.version) &&
        item.version >= 1 &&
        item.version < upper &&
        typeof item.title === 'string' &&
        typeof item.created_at === 'string' &&
        Number.isFinite(Date.parse(item.created_at))
    );
}

async function loadHistory() {
    if (!historyOpen.value || !canReadHistory.value || historyLoading.value) return;
    const controller = new AbortController();
    listRequest = controller;
    const { signal } = controller;
    const before = historyBefore.value;
    historyLoading.value = true;
    historyError.value = false;
    try {
        const { status, body } = await request(
            historyPath + (before === null ? '' : '?before=' + before),
            'GET',
            undefined,
            signal
        );
        if (signal.aborted) return;
        if (status === 401) return askForKey();
        if (
            status !== 200 ||
            body?.publication_id !== props.uid.toLowerCase() ||
            !Array.isArray(body.items) ||
            body.items.length > 20 ||
            !Number.isSafeInteger(body.current_version) ||
            body.current_version < 0 ||
            !body.items.every(
                (item, index, rows) =>
                    validVersion(item, index ? rows[index - 1].version : before ?? Infinity) &&
                    item.version <= body.current_version
            ) ||
            (body.next_before !== null &&
                (body.items.length !== 20 || body.next_before !== body.items[19].version))
        )
            throw new Error('Некорректный список версий.');
        const trigger = historyMore.value;
        const continueWithKeyboard = before !== null && trigger === document.activeElement;
        historyRows.value = [...historyRows.value, ...body.items];
        historyBefore.value = body.next_before;
        historyLoaded.value = true;
        if (continueWithKeyboard) {
            await nextTick();
            if (
                !signal.aborted &&
                (document.activeElement === trigger || document.activeElement === document.body)
            ) {
                const version = body.items[0]?.version;
                const firstNew = historyList.value?.querySelector(
                    '[data-history-version="' + version + '"]'
                );
                (firstNew || historyToggle.value)?.focus();
            }
        }
    } catch {
        if (!signal.aborted) historyError.value = true;
    } finally {
        if (!signal.aborted) historyLoading.value = false;
    }
}

async function loadRevision(version) {
    if (
        !historyOpen.value ||
        !canReadHistory.value ||
        !historyRows.value.some(row => row.version === version)
    )
        return;
    revisionRequest?.abort();
    const controller = new AbortController();
    revisionRequest = controller;
    const { signal } = controller;
    selectedVersion.value = version;
    revision.value = null;
    revisionLoading.value = true;
    revisionError.value = false;
    try {
        const result = await request(historyPath + '/' + version, 'GET', undefined, signal);
        if (signal.aborted) return;
        if (result.status === 401) return askForKey();
        if (result.status !== 200) throw new Error('Версия недоступна.');
        const item = readResult(result);
        if (item.version !== version || !validVersion(item, Infinity))
            throw new Error('Некорректная версия.');
        revision.value = item;
    } catch {
        if (!signal.aborted) revisionError.value = true;
    } finally {
        if (!signal.aborted) revisionLoading.value = false;
    }
}

watch(
    canReadHistory,
    allowed => {
        if (!allowed) closeHistory();
    },
    { flush: 'sync' }
);

function beforeUnload(event) {
    if (
        importDialog.value?.working ||
        importDialog.value?.dirty ||
        mayLoseDraft.value ||
        publishing.value ||
        publicationUnknown.value ||
        creating.value ||
        creationDirty.value ||
        creationUnknown.value ||
        categoryOutcomeUnknown.value
    ) {
        event.preventDefault();
        event.returnValue = '';
    }
}

const robots = document.createElement('meta');
robots.name = 'robots';
robots.content = 'noindex, nofollow';
onMounted(() => {
    document.title = listMode ? 'Черновики редакции · Логос' : 'Черновик · Логос';
    document.head.appendChild(robots);
    window.addEventListener('beforeunload', beforeUnload);
    if (!openScannedQr()) refresh();
});

function openScannedQr() {
    const id = scannedQr();
    if (!id || busy.value || blocked) return false;
    cancelDesktopQr();
    qrPhoneId.value = id;
    qrPhoneCode.value = '';
    qrApproved.value = false;
    needsLogin.value = false;
    authorized.value = false;
    void router.replace({ hash: '' });
    execute(previewPhone);
    return true;
}

watch([() => route.hash, busy], () => openScannedQr());

function leaveDraft() {
    if (
        importDialog.value?.working ||
        (importDialog.value?.dirty &&
            !window.confirm(
                'Есть незавершённый импорт. Покинуть редактор? Для восстановления могут потребоваться прежние файлы.'
            )) ||
        creating.value ||
        publishing.value ||
        ((mayLoseDraft.value ||
            publicationUnknown.value ||
            creationDirty.value ||
            creationUnknown.value ||
            categoryOutcomeUnknown.value) &&
            !window.confirm(exitWarning))
    )
        return false;
    closePreview();
    return true;
}

watch(editorTabs, tabs => {
    if (!tabs.some(tab => tab.id === activeTab.value)) activeTab.value = 'content';
});
onBeforeRouteLeave(
    to =>
        (confirmedCreation.value &&
            to.name === 'editor-draft' &&
            to.params.uid === confirmedCreation.value) ||
        leaveDraft()
);
onBeforeRouteUpdate(async (to, from) => {
    const allowed =
        (to.path === from.path &&
            !(from.query.mode === 'create' && to.query.mode !== 'create') &&
            !importOpen.value) ||
        leaveDraft();
    if (!allowed) return false;
    if (
        listMode &&
        to.name === 'editor-drafts' &&
        to.query.mode !== 'create' &&
        editorSection(to.query.section, capability.value?.permissions || []) === 'materials' &&
        draftListLoaded.value
    )
        return syncCatalogRoute(to);
    return true;
});
onBeforeUnmount(() => {
    window.clearTimeout(saveToastTimer);
    cancelDesktopQr();
    closePreview();
    closeHistory();
    requests.abort();
    window.removeEventListener('beforeunload', beforeUnload);
    robots.remove();
});
</script>

<style scoped>
.draft-workspace {
    padding-block: 14px 28px;
}
@media (min-width: 1280px) {
    .draft-workspace {
        width: min(1440px, calc(100% - 64px));
    }
}
@media (min-width: 1000px) and (min-height: 640px) {
    .draft-actions--sticky {
        align-self: start;
        position: sticky;
        top: 76px;
    }
}
.draft-heading {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 12px;
    margin-bottom: 12px;
}
.draft-heading__title {
    display: flex;
    align-items: center;
    gap: 6px 12px;
    flex-wrap: wrap;
    min-width: 0;
}
.draft-heading__actions {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    flex-wrap: wrap;
    gap: 6px;
    min-width: 0;
}
.draft-compact-status {
    margin: 0;
    color: var(--color-text-muted);
    font-size: 12px;
}
.draft-compact-status--empty {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
}
.draft-save-toast {
    position: fixed;
    right: 16px;
    bottom: 20px;
    z-index: 20;
    max-width: calc(100vw - 32px);
    padding: 10px 16px;
    border: 1px solid var(--color-border);
    border-radius: 8px;
    color: var(--color-accent-dark);
    background: var(--color-surface);
    box-shadow: 0 3px 14px #0002;
    font-size: 14px;
    font-weight: 650;
    pointer-events: none;
}
.draft-save-toast--empty {
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
    padding: 0;
    border: 0;
}
.draft-heading h1 {
    margin: 0;
    font-size: 26px;
    line-height: 1.2;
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
    gap: 12px;
}
.draft-panel {
    display: grid;
    min-width: 0;
    align-content: start;
    gap: 10px;
    border: 1px solid var(--color-border);
    border-radius: 10px;
    background: var(--color-surface);
    padding: 12px 14px;
}
.draft-preview,
.draft-history {
    margin-top: 18px;
}
.preview-outline {
    margin-bottom: 18px;
}
.preview-outline summary {
    cursor: pointer;
    font-weight: 700;
}
.preview-outline ul {
    max-height: 16rem;
    overflow: auto;
    padding: 4px;
    margin: 8px 0 0;
    list-style: none;
}
.preview-outline button {
    min-height: 44px;
    width: 100%;
    border: 0;
    background: transparent;
    color: var(--color-accent-dark);
    cursor: pointer;
    font: inherit;
    text-align: start;
    overflow-wrap: anywhere;
}
.preview-outline .preview-outline__subsection {
    padding-inline-start: 24px;
}
.draft-blocks > * + * {
    margin-top: 12px;
}
[aria-label='Статус материалов'] [aria-disabled='true'] {
    opacity: 0.65;
}
[aria-label='Статус материалов'] [aria-pressed='true'] {
    font-weight: 700;
    border-color: var(--color-accent-dark);
}
.draft-create {
    margin-bottom: 18px;
}
.draft-create h2 {
    margin: 0;
}
.draft-preview h2,
.draft-preview h3,
.draft-history h2,
.draft-history h3 {
    overflow-wrap: anywhere;
    margin: 0;
}
.history-body,
.history-list,
.history-list li {
    display: grid;
    gap: 10px;
}
.history-list {
    padding: 0;
    list-style: none;
}
.materials-workspace {
    display: grid;
    gap: 12px;
}
.material-rubrics,
.material-results {
    min-width: 0;
}
.material-rubrics h3 {
    margin: 0 0 8px;
}
.material-rubrics ul {
    display: grid;
    gap: 6px;
    list-style: none;
    padding: 0;
    margin: 0 0 8px;
}
.material-rubrics button {
    width: 100%;
    overflow-wrap: anywhere;
    white-space: normal;
    text-align: start;
}
.material-rubrics [aria-pressed='true'] {
    font-weight: 700;
}
.material-rubrics [data-depth='1'] {
    padding-inline-start: 1.5rem;
}
.material-rubrics [data-depth='2'] {
    padding-inline-start: 2rem;
}
.material-rubrics [data-depth='3'] {
    padding-inline-start: 2.5rem;
}
@media (min-width: 760px) {
    .materials-workspace {
        grid-template-columns: minmax(180px, 250px) minmax(0, 1fr);
    }
}
.history-list button,
.draft-list a {
    overflow-wrap: anywhere;
    white-space: normal;
    text-align: left;
}
.history-list time {
    color: var(--color-text-muted);
}
.history-list [aria-pressed='true'] {
    font-weight: 700;
}
.draft-panel p {
    margin: 0;
}
.draft-panel input,
.draft-panel textarea,
.draft-panel select {
    width: 100%;
    max-width: 100%;
    border: 1px solid var(--color-border);
    border-radius: 10px;
    padding: 10px;
    font: inherit;
    color: inherit;
    background: var(--color-surface-muted);
}
.publication-images label {
    display: flex;
    align-items: baseline;
    gap: 8px;
}
.publication-images input[type='checkbox'] {
    width: auto;
    flex: none;
    margin: 0;
}
.draft-panel textarea {
    min-height: 240px;
    resize: vertical;
}
.draft-panel label {
    font-weight: 700;
}
.revision-comparison {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 16px;
}
.revision-comparison h4 {
    margin: 0;
}
.revision-comparison p {
    overflow-wrap: anywhere;
}
@media (max-width: 750px) {
    .revision-comparison {
        grid-template-columns: minmax(0, 1fr);
    }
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
.draft-login form {
    display: grid;
    gap: 10px;
}
.editor-qr {
    display: grid;
    justify-items: start;
    gap: 6px;
}
.editor-qr img {
    max-width: 100%;
    height: auto;
    background: #fff;
}
.qr-code-number {
    font-size: 1.35rem;
    letter-spacing: 0.16em;
}
.muted {
    color: var(--color-text-muted);
}
@media (max-width: 750px) {
    .draft-grid {
        grid-template-columns: minmax(0, 1fr);
    }
}

.catalog-header-actions,
.catalog-filters,
.catalog-location {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
}
.catalog-panel {
    padding: 10px;
}
.catalog-location {
    justify-content: space-between;
    margin-bottom: 8px;
    min-width: 0;
}
.catalog-breadcrumbs {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 5px;
    list-style: none;
    padding: 0;
    margin: 0;
    min-width: 0;
    font-size: 13px;
}
.catalog-breadcrumbs li {
    display: flex;
    gap: 5px;
    align-items: baseline;
    min-width: 0;
    overflow-wrap: anywhere;
}
.catalog-breadcrumbs button {
    border: 0;
    color: var(--color-accent-dark);
    background: transparent;
    padding: 4px 0;
    cursor: pointer;
    font: inherit;
    text-align: left;
}
.catalog-breadcrumbs [aria-current='page'] {
    font-weight: 700;
}
.catalog-heading {
    font-size: 20px;
    margin: 0 0 4px;
    overflow-wrap: anywhere;
}
.catalog-description {
    font-size: 13px;
    color: var(--color-text-muted);
    margin: 0 0 10px;
}
.catalog-filters {
    margin-bottom: 10px;
}
.catalog-filters [aria-pressed='true'],
.material-rubrics [aria-pressed='true'] {
    background: var(--color-accent-soft);
    color: var(--color-accent-dark);
    border-color: var(--color-accent-dark);
    font-weight: 750;
}
.material-rubrics {
    padding: 10px;
    border: 1px solid var(--color-border);
    border-radius: 8px;
    background: #f0efe9;
}
.material-rubrics h2 {
    margin: 0 0 8px;
    font-size: 15px;
}
.material-rubrics .catalog-all-articles {
    min-height: 34px;
    margin-bottom: 6px;
    justify-content: flex-start;
    font-size: 13px;
}
.material-rubrics .catalog-root {
    display: flex;
    align-items: center;
    gap: 6px;
    justify-content: flex-start;
    margin-bottom: 6px;
    padding: 7px;
    min-height: 36px;
}
.material-rubrics .catalog-tree {
    gap: 2px;
    max-height: calc(100vh - 220px);
    overflow-y: auto;
    overflow-x: hidden;
    min-height: 120px;
    border-top: 1px solid var(--color-border);
    padding-top: 6px;
}
.catalog-tree-row {
    display: grid;
    grid-template-columns: 19px minmax(0, 1fr);
    align-items: center;
    min-width: 0;
    padding-inline-start: calc(var(--tree-depth, 0) * 9px);
}
.catalog-tree-row[data-depth='1'] {
    --tree-depth: 1;
}
.catalog-tree-row[data-depth='2'] {
    --tree-depth: 2;
}
.catalog-tree-row[data-depth='3'] {
    --tree-depth: 3;
}
.catalog-tree-row[data-depth='4'] {
    --tree-depth: 4;
}
.catalog-tree-row[data-depth='5'] {
    --tree-depth: 5;
}
.catalog-tree-row[data-depth='6'] {
    --tree-depth: 6;
}
.material-rubrics .catalog-tree-toggle {
    display: grid;
    place-items: center;
    min-height: 30px;
    width: 19px;
    border: 0;
    background: transparent;
    color: var(--color-text-muted);
    cursor: pointer;
    padding: 0;
}
.material-rubrics .catalog-tree-name {
    display: flex;
    align-items: center;
    justify-content: flex-start;
    gap: 6px;
    border-color: transparent;
    background: transparent;
    padding: 6px 5px;
    min-height: 34px;
    min-width: 0;
    font-size: 13px;
}
.material-rubrics .catalog-tree-name[aria-pressed='true'] {
    background: var(--color-accent-soft);
    border-color: var(--color-accent-dark);
}
.catalog-tree-name > svg,
.catalog-root > svg {
    flex: 0 0 auto;
}
.catalog-tree-name > span {
    min-width: 0;
    overflow-wrap: anywhere;
}
.material-rubrics .catalog-tree-name small {
    font-size: 11px;
    color: var(--color-text-muted);
}
.catalog-rows {
    display: grid;
    gap: 7px;
    padding: 0;
    margin: 0 0 8px;
    list-style: none;
}
.catalog-row.catalog-card {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto auto;
    gap: 8px 10px;
    align-items: center;
    min-width: 0;
    border: 1px solid var(--color-border);
    border-radius: 8px;
    padding: 8px 10px;
    background: var(--color-surface, #f8f7f3);
}
.catalog-card--folder {
    grid-template-columns: minmax(0, 1fr) auto !important;
}
.catalog-row .catalog-name {
    display: flex;
    align-items: center;
    gap: 9px;
    font: inherit;
    font-weight: 650;
    text-align: start;
    color: var(--color-accent-dark);
    background: none;
    border: 0;
    text-decoration: none;
    padding: 0;
    overflow-wrap: anywhere;
    cursor: pointer;
    min-width: 0;
}
.catalog-name:hover .catalog-card-title {
    text-decoration: underline;
}
.catalog-icon {
    display: grid;
    place-items: center;
    width: 36px;
    height: 36px;
    flex: 0 0 36px;
    border-radius: 8px;
}
.catalog-icon svg {
    width: 21px;
    height: 21px;
}
.catalog-icon--folder {
    background: #f2e8cc;
    color: #80621d;
}
.catalog-icon--article {
    background: #dcebe1;
    color: #1d6149;
}
.catalog-card-title {
    display: block;
    min-width: 0;
    overflow-wrap: anywhere;
}
.catalog-card-title small {
    display: block;
    font-size: 12px;
    font-weight: 400;
    color: var(--color-text-muted);
    margin-top: 3px;
}
.catalog-card-title time {
    font: inherit;
}
.catalog-badge {
    font-size: 12px;
    padding: 4px 7px;
    border-radius: 6px;
    background: #e6e5e0;
    color: #4b5563;
    white-space: normal;
}
.catalog-badge[data-status='published'] {
    background: #dcece0;
    color: #1d6149;
}
.catalog-badge[data-status='draft'] {
    background: #f1e7ce;
    color: #695a2e;
}
.catalog-row .button {
    justify-self: end;
}
.catalog-card-actions {
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: 5px;
    min-width: 0;
}
.catalog-card-actions .button {
    white-space: normal;
}
.catalog-empty {
    padding: 10px 0;
    color: var(--color-text-muted);
}
.catalog-mobile-category,
.catalog-mobile-category-state,
.catalog-mobile-status {
    display: none;
}
.editor-save-bar {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
    margin-bottom: 10px;
}
.editor-save-bar > p[role='status'] {
    font-weight: 650;
    flex: 1 1 200px;
}
.editor-save-bar > p.muted {
    font-size: 12px;
}
.editor-save-bar > [role='alert'] {
    flex: 1 1 100%;
}
.editor-save-bar > details {
    flex: 1 1 100%;
}
#editor-panel-media,
#editor-panel-metadata {
    margin-bottom: 10px;
}
@media (max-width: 980px) {
    .catalog-filters {
        display: none;
    }
    .catalog-mobile-category-state {
        display: block;
        margin-bottom: 8px;
    }
    .catalog-mobile-status {
        display: grid;
        grid-template-columns: auto minmax(0, 1fr);
        align-items: center;
        gap: 8px;
        margin-bottom: 10px;
    }
    .catalog-mobile-status select {
        min-height: 44px;
        min-width: 0;
    }
    .catalog-up {
        min-width: 44px;
        min-height: 44px;
    }
    .catalog-up-label {
        display: none;
    }
    .catalog-location {
        gap: 4px;
    }
    .catalog-mobile-category {
        display: grid;
        gap: 4px;
        margin-bottom: 8px;
    }
    .catalog-panel .material-rubrics {
        display: none;
    }
    .catalog-panel .materials-workspace {
        grid-template-columns: minmax(0, 1fr);
    }
    .catalog-row.catalog-card {
        grid-template-columns: minmax(0, 1fr);
        gap: 7px;
        padding: 8px;
    }
    .catalog-card--folder {
        grid-template-columns: minmax(0, 1fr) !important;
    }
    .catalog-row .catalog-name {
        min-height: 44px;
    }
    .catalog-row .catalog-badge {
        justify-self: start;
    }
    .catalog-card-actions {
        justify-content: flex-start;
    }
    .catalog-row .button,
    .catalog-breadcrumbs button {
        min-height: 44px;
        justify-self: start;
    }
    .catalog-card-actions .button {
        padding-inline: 8px;
    }
    .draft-heading h1 {
        font-size: 24px;
    }
}
/* Keep the same editor instance and cursor while an optional private note panel is open. */
.note-transfer-layout {
    min-width: 0;
    display: grid;
    gap: 8px;
}
@media (min-width: 1150px) {
    .note-transfer-layout:has(.note-transfer[open]) {
        grid-template-columns: minmax(0, 1fr) minmax(240px, 30%);
        align-items: start;
    }
    .note-transfer-layout:has(.note-transfer[open]) > .note-transfer {
        grid-column: 2;
        grid-row: 1;
    }
    .note-transfer-layout:has(.note-transfer[open]) > :not(.note-transfer) {
        grid-column: 1;
        grid-row: 1;
    }
}
</style>
