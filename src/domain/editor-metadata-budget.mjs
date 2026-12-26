// Match the backend's bounded raw lifecycle JSON request in UTF-8.
export const MAX_METADATA_BYTES = 256 * 1024;

export function metadataLifecyclePayload(version, stateVersion, metadata) {
    return {
        operation: 'metadata',
        expected_version: version,
        expected_state_version: stateVersion,
        metadata
    };
}
export function metadataRequestBytes(version, stateVersion, metadata) {
    return new TextEncoder().encode(
        JSON.stringify(metadataLifecyclePayload(version, stateVersion, metadata))
    ).length;
}
