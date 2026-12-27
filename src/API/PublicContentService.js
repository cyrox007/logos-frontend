import $api from '.';
import Config from '@/Config';

const EXPECTED_CONTRACT = 'jsint-public-v1';

const sitePath = () => `/api/public/v1/sites/${encodeURIComponent(Config.siteKey)}`;

const assertContract = response => {
    const contract = response.headers?.['x-jsint-public-api'];
    if (contract !== EXPECTED_CONTRACT) {
        throw new Error(
            `Несовместимый публичный API: ожидался ${EXPECTED_CONTRACT}, получено ${
                contract || 'без версии'
            }`
        );
    }
    return response;
};

const get = async (path, options = {}) => {
    const response = await $api.get(path, options);
    return assertContract(response);
};

export default class PublicContentService {
    static async getBootstrap(limit = 12) {
        const response = await get(`${sitePath()}/bootstrap`, {
            params: { limit }
        });
        if (response.data?.contract !== EXPECTED_CONTRACT) {
            throw new Error('Backend вернул несовместимый bootstrap-контракт.');
        }
        return response;
    }

    static async getCategories() {
        return get(`${sitePath()}/categories`);
    }

    static async getCategory(slug) {
        return get(`${sitePath()}/categories/${encodeURIComponent(slug)}`);
    }

    static async getPublications(params = {}) {
        return get(`${sitePath()}/publications`, { params });
    }

    static async getPublication(slug) {
        return get(`${sitePath()}/publications/${encodeURIComponent(slug)}`);
    }

    static async getAuthor(authorId, params = {}) {
        return get(`${sitePath()}/authors/${encodeURIComponent(authorId)}`, { params });
    }

    static async getDictionary(params = {}) {
        return get(`${sitePath()}/dictionary`, { params });
    }

    static async getScriptureBooks() {
        return get(`${sitePath()}/scripture-books`);
    }

    static async getSources(params = {}) {
        return get(`${sitePath()}/sources`, { params });
    }

    static async getReference(kind, id, params = {}) {
        return get(`${sitePath()}/${kind}/${encodeURIComponent(id)}`, { params });
    }

    static async getCollections() {
        return get(`${sitePath()}/collections`);
    }

    static async getCollection(slug) {
        return get(`${sitePath()}/collections/${encodeURIComponent(slug)}`);
    }

    static async getSettings() {
        return get(`${sitePath()}/settings`);
    }

    static async getPage(slug) {
        return get(`${sitePath()}/pages/${encodeURIComponent(slug)}`);
    }
}

export { EXPECTED_CONTRACT };
