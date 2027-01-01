import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { ApiError } from '../api/client';
import { api } from '../api/endpoints';
import type { Carrier, CarrierInput } from '../api/types';
import { GOVERNORATES } from '../governorates';
import { useI18n } from '../i18n';
import { Code, State, Table } from '../ui/parts';

const CAN = ['to_door', 'collects', 'cold'] as const;
const BLANK: CarrierInput = {
  name_ar: '',
  name_en: '',
  phone: null,
  governorates: GOVERNORATES.map(({ code }) => code),
  days: 3,
  to_door: true,
  collects: false,
  cold: false,
  fee_same: null,
  fee_other: null,
  is_on: true,
};

/** The companies that people may choose from. Nobody else can add one, and none is ever deleted: switched off,
 * it stays with the reservations it has. */
export function CarriersPage() {
  const { t, number, governorate, language } = useI18n();
  const [open, setOpen] = useState<Carrier | 'new' | null>(null);
  const query = useQuery({ queryKey: ['carriers'], queryFn: api.carriers });
  const nameOf = (row: Carrier) => (language === 'ar' ? row.name_ar : row.name_en);
  const fee = (value: string | null) => (value === null ? t('carriers.ask') : number(Number(value)));
  return (
    <>
      <h1>{t('nav.carriers')}</h1>
      <State query={query} />
      {query.data ? (
        <>
          <p className="note">{t(query.data.open ? 'carriers.open' : 'carriers.locked')}</p>
          {open ? (
            <CarrierForm
              key={open === 'new' ? 'new' : open.id}
              start={open === 'new' ? BLANK : open}
              label={open === 'new' ? t('carriers.add') : t('carriers.editOne', { name: nameOf(open) })}
              save={(body) => (open === 'new' ? api.addCarrier(body) : api.changeCarrier(open.id, body))}
              onClose={() => setOpen(null)}
            />
          ) : (
            <div>
              <button type="button" className="main" onClick={() => setOpen('new')}>
                {t('carriers.add')}
              </button>
            </div>
          )}
          <Table
            label={t('nav.carriers')}
            rows={query.data.items}
            rowKey={(row) => row.id}
            empty={t('carriers.none')}
            columns={[
              {
                head: t('nav.carriers'),
                cell: (row) => (
                  <>
                    <b>
                      <bdi>{nameOf(row)}</bdi>
                    </b>
                    <div className={row.is_on ? 'ok' : 'soft'}>
                      {t(row.is_on ? 'carriers.is_on' : 'carriers.off')}
                    </div>
                    {row.phone ? <Code>{row.phone}</Code> : null}
                  </>
                ),
              },
              {
                head: t('col.governorate'),
                className: 'long',
                cell: (row) =>
                  row.governorates.length === GOVERNORATES.length
                    ? t('carriers.all')
                    : row.governorates.map(governorate).join(language === 'ar' ? '، ' : ', '),
              },
              {
                head: t('carriers.can'),
                className: 'long',
                cell: (row) => (
                  <>
                    {t('carriers.daysN', { n: row.days })}
                    {CAN.filter((name) => row[name]).map((name) => (
                      <div key={name}>{t(`carriers.${name}`)}</div>
                    ))}
                  </>
                ),
              },
              { head: t('carriers.fee'), cell: (row) => `${fee(row.fee_same)} / ${fee(row.fee_other)}` },
              { head: t('carriers.offers'), cell: (row) => number(row.offers) },
              { head: t('carriers.away'), cell: (row) => number(row.on_the_way) },
              {
                head: '',
                cell: (row) => (
                  <button
                    type="button"
                    className="link"
                    aria-label={t('carriers.editOne', { name: nameOf(row) })}
                    onClick={() => setOpen(row)}
                  >
                    {t('names.edit')}
                  </button>
                ),
              },
            ]}
          />
        </>
      ) : null}
    </>
  );
}

interface CarrierFormProps {
  start: CarrierInput;
  label: string;
  save: (body: CarrierInput) => Promise<Carrier>;
  onClose: () => void;
}
function CarrierForm({ start, label, save, onClose }: CarrierFormProps) {
  const { t, error, language } = useI18n();
  const queries = useQueryClient();
  const saving = useMutation({
    mutationFn: save,
    onSuccess: async () => {
      onClose();
      await queries.invalidateQueries({ queryKey: ['carriers'] });
    },
  });
  const wrong = saving.error instanceof ApiError ? String(saving.error.details.field ?? '') : '';
  const text = (name: 'name_ar' | 'name_en', title: string) => (
    <label className="field">
      {title}
      <input
        name={name}
        required
        minLength={2}
        maxLength={60}
        dir={name === 'name_ar' ? 'rtl' : 'ltr'}
        lang={name === 'name_ar' ? 'ar' : 'en'}
        defaultValue={start[name]}
      />
    </label>
  );
  const sum = (name: 'fee_same' | 'fee_other', title: string) => (
    <label className="field">
      {title}
      <input name={name} type="number" min={0} step="0.01" dir="ltr" defaultValue={start[name] ?? ''} />
    </label>
  );
  return (
    <form
      className="filters product-form"
      aria-label={label}
      onSubmit={(event) => {
        event.preventDefault();
        const values = new FormData(event.currentTarget);
        const typed = (name: string) => String(values.get(name) ?? '').trim();
        saving.mutate({
          name_ar: typed('name_ar'),
          name_en: typed('name_en'),
          phone: typed('phone') || null,
          governorates: values.getAll('governorates').map(String),
          days: Number(typed('days')),
          to_door: values.has('to_door'),
          collects: values.has('collects'),
          cold: values.has('cold'),
          fee_same: typed('fee_same') || null,
          fee_other: typed('fee_other') || null,
          is_on: values.has('is_on'),
        });
      }}
    >
      {text('name_ar', t('names.ar'))}
      {text('name_en', t('names.en'))}
      <label className="field">
        {t('col.phone')}
        <input name="phone" type="tel" dir="ltr" maxLength={30} defaultValue={start.phone ?? ''} />
      </label>
      <label className="field">
        {t('carriers.days')}
        <input name="days" type="number" min={1} max={14} required dir="ltr" defaultValue={start.days} />
      </label>
      {sum('fee_same', t('carriers.feeSame'))}
      {sum('fee_other', t('carriers.feeOther'))}
      <fieldset className="ticks">
        <legend>{t('carriers.governorates')}</legend>
        {GOVERNORATES.map(({ code, ar, en }) => (
          <label key={code}>
            <input
              type="checkbox"
              name="governorates"
              value={code}
              defaultChecked={start.governorates.includes(code)}
            />
            {language === 'ar' ? ar : en}
          </label>
        ))}
      </fieldset>
      <fieldset className="ticks">
        <legend>{t('carriers.can')}</legend>
        {([...CAN, 'is_on'] as const).map((name) => (
          <label key={name}>
            <input type="checkbox" name={name} defaultChecked={start[name]} />
            {t(`carriers.${name}`)}
          </label>
        ))}
      </fieldset>
      <button type="submit" className="main" disabled={saving.isPending}>
        {t(saving.isPending ? 'common.loading' : 'common.save')}
      </button>
      <button type="button" onClick={onClose}>
        {t('common.cancel')}
      </button>
      {saving.error ? (
        <p role="alert" className="note danger">
          {wrong === 'phone'
            ? t('carriers.badPhone')
            : wrong.startsWith('governorates')
              ? t('carriers.noPlace')
              : error(saving.error)}
        </p>
      ) : null}
    </form>
  );
}
