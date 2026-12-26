const uuid = '[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}';
const publicMediaPath = new RegExp(
    '^/api/public/v1/sites/logos/(?:publications/' +
        uuid +
        '/images|' +
        'categories/' +
        uuid +
        '/cover)/' +
        uuid +
        '$'
);

export const safePublicImage = value => typeof value === 'string' && publicMediaPath.test(value);
export const publicCover = item => {
    const cover = item?.cover_image;
    return cover && safePublicImage(cover.url) && typeof cover.alt === 'string' ? cover : null;
};
