import { shallowRef } from 'vue';
import PublicContentService from '@/API/PublicContentService';
export const siteSettings = shallowRef({});
let pending;
export function loadSiteSettings(refresh = false) {
    if (pending && !refresh) return pending;
    pending = PublicContentService.getSettings()
        .then(response => {
            siteSettings.value = response.data.settings || {};
            return siteSettings.value;
        })
        .catch(() => siteSettings.value);
    return pending;
}
export const defaultMenu = [
    { label: 'Главная', path: '/' },
    { label: 'Каталог знаний', path: '/catalog' },
    { label: 'Словарь', path: '/dictionary' },
    { label: 'Источники', path: '/sources' },
    { label: 'О проекте', path: '/#principles' }
];
