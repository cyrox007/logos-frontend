// Comparison is display-only, bounded; never inserts parsed HTML into the DOM.
export function proposalBlocks(html, limit = 80) {
    const template = document.createElement('template');
    template.innerHTML = html;
    const blocks = [...template.content.childNodes].filter(
        n => n.nodeType === 1 || (n.nodeType === 3 && n.textContent.trim())
    );
    return {
        blocks: blocks.slice(0, limit).map((node, index) => ({
            number: index + 1,
            kind: node.nodeName.toLowerCase(),
            text: node.textContent.slice(0, 1200),
            signature: node.outerHTML || node.textContent
        })),
        total: blocks.length
    };
}
export async function proposalHash(title, content) {
    const bytes = new TextEncoder().encode(JSON.stringify([title, content]));
    return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)))
        .map(v => v.toString(16).padStart(2, '0'))
        .join('');
}

// Exact common prefix and suffix, with the intervening range marked changed.
// No guessed block equivalences, especially with insertions/reordered duplicates.
export function compareProposalBlocks(base, candidate) {
    const a = proposalBlocks(base),
        b = proposalBlocks(candidate);
    let prefix = 0,
        suffix = 0;
    while (
        prefix < a.blocks.length &&
        prefix < b.blocks.length &&
        a.blocks[prefix].signature === b.blocks[prefix].signature
    )
        prefix++;
    if (a.total === a.blocks.length && b.total === b.blocks.length) {
        while (
            suffix < a.blocks.length - prefix &&
            suffix < b.blocks.length - prefix &&
            a.blocks[a.blocks.length - 1 - suffix].signature ===
                b.blocks[b.blocks.length - 1 - suffix].signature
        )
            suffix++;
    }
    return {
        ...b,
        blocks: b.blocks.map((block, i) => ({
            ...block,
            changed: i >= prefix && i < b.blocks.length - suffix
        })),
        truncated: a.total > a.blocks.length || b.total > b.blocks.length
    };
}
