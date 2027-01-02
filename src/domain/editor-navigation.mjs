const sections = {
    materials: 'read',
    research: 'read',
    notes: 'read',
    methodology: 'read',
    sources: 'read',
    media: 'media_read',
    users: 'users',
    audit: 'audit'
};

export function editorSection(value, permissions) {
    return typeof value === 'string' &&
        Object.prototype.hasOwnProperty.call(sections, value) &&
        permissions.includes(sections[value])
        ? value
        : 'materials';
}

export function editorNavigation({ permissions, routeName, section, query, hasRoute }) {
    if (!Array.isArray(permissions) || !permissions.includes('read')) return [];
    const list = routeName === 'editor-drafts';
    const sectionEntry = (key, label) => ({
        key,
        label,
        active: list
            ? section === key
            : key === 'materials' &&
              ['editor-draft', 'editor-categories', 'editor-collections'].includes(routeName),
        ...(list
            ? {}
            : {
                  to: {
                      name: 'editor-drafts',
                      query: { ...query, ...(key === 'materials' ? {} : { section: key }) }
                  }
              })
    });
    const routeEntry = (key, label, name) => ({
        key,
        label,
        active: routeName === name,
        to: { name }
    });
    const entries = [
        sectionEntry('materials', 'Статьи и разделы'),
        sectionEntry('research', 'Исследования'),
        sectionEntry('notes', 'Заметки'),
        sectionEntry('methodology', 'Методология'),
        sectionEntry('sources', 'Источники')
    ];
    if (permissions.includes('media_read')) entries.push(sectionEntry('media', 'Медиатека'));
    if (permissions.includes('users')) {
        entries.push(sectionEntry('users', 'Пользователи'));
        if (hasRoute('editor-settings'))
            entries.push(routeEntry('settings', 'Настройки сайта', 'editor-settings'));
    }
    if (permissions.includes('audit')) entries.push(sectionEntry('audit', 'Журнал'));
    return entries;
}
