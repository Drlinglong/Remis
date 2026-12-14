import React from 'react';
import { useTranslation } from 'react-i18next';
import Studio from '../vic3/Studio';

export default function EventRenderer() {
    const { i18n } = useTranslation();
    return <Studio language={i18n.language} />;
}
