// Native constraint state remains authoritative even for mounted hidden tab panels.
export function firstInvalidField(form) {
    return Array.from(form.elements).find(field => field.willValidate && !field.validity.valid);
}

export function editorValidationMessage(field) {
    const label = field.labels?.[0]?.textContent?.trim() || 'Проверьте поле';
    const state = field.validity;
    const reason = state.valueMissing
        ? 'Заполните обязательное поле.'
        : state.rangeOverflow || state.rangeUnderflow || state.stepMismatch
        ? 'Значение вне допустимого диапазона.'
        : state.tooLong || state.tooShort
        ? 'Проверьте длину значения.'
        : 'Проверьте формат значения.';
    return `${label}: ${reason}`;
}
