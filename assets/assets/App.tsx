import { useEffect, useRef, useState } from 'react';
import vshLogo from './assets/vsh-logo.png?inline';
import camelWatermark from './assets/camel-watermark.jpg?inline';

type IconName = 'file' | 'download' | 'print' | 'check' | 'plus' | 'trash' | 'chevron' | 'save';
function Icon({ name }: { name: IconName }) {
  const paths: Record<IconName, string> = {
    file: 'M14 2H5v20h14V7z M14 2v6h5 M8 12h8 M8 16h6',
    download: 'M12 3v12 m-5-5 5 5 5-5 M4 16v5h16v-5',
    print: 'M6 8V3h12v5 M6 17H3V9h18v8h-3 M6 14h12v8H6z M17 11h1',
    check: 'm5 12 4 4L19 6', plus: 'M12 5v14 M5 12h14',
    trash: 'M3 6h18 M9 6V3h6v3 M5 6l1 15h12l1-15 M10 10v7 M14 10v7',
    chevron: 'm9 5 7 7-7 7', save: 'M5 3h12l4 4v14H3V3z M7 3v6h10V3 M7 21v-8h10v8',
  };
  return <svg className="h-4 w-4 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={paths[name]} /></svg>;
}

function Logo({ watermark = false }: { watermark?: boolean }) {
  const [failed, setFailed] = useState(false);
  return <div aria-hidden={watermark || undefined} className={watermark ? 'flex w-[650px] flex-col items-center text-center' : 'w-20 shrink-0 text-center'}>
    {failed ? <svg role={watermark ? undefined : 'img'} aria-label={watermark ? undefined : 'VSH News TV'} viewBox="0 0 160 180" className={watermark ? 'h-[290px] w-[290px] shrink-0' : 'h-[122px] w-[104px] shrink-0'}><rect width="160" height="180" rx="6" fill="#b91c1c" /><text x="80" y="95" textAnchor="middle" fill="white" fontSize="52" fontWeight="900">VSH</text><rect y="138" width="160" height="42" fill="#d4af37" /><text x="80" y="166" textAnchor="middle" fill="#111827" fontSize="25" fontWeight="700">NEWS</text></svg>
      : <img src={watermark ? camelWatermark : vshLogo} alt={watermark ? '' : 'VSH News TV company logo'} onError={() => setFailed(true)} className={watermark ? 'h-[420px] w-[520px] object-contain mix-blend-multiply' : 'h-[90px] w-20 object-contain'} />}
    {watermark && <p className="mt-1 text-[28px] leading-[1.45] font-bold tracking-wide text-[#081d30]">Visionary Baluchistan Media<br />Corporation (Pvt) Ltd.</p>}
  </div>;
}

type Entry = { id: number; description: string; code: string; debit: number; credit: number };
const defaultDetails = {
  voucher: 'RV-2026-0042', date: '2026-04-15', cheque: 'CHQ-008721', reference: 'INV-2026-0189',
  party: 'Pak Media Advertising (Pvt) Ltd', particulars: 'Receipt against advertising airtime — April 2026',
  address: '[Uzma Arcade, Suite No.201, 2nd Floor, Khayaban e Iqbal, Block 7,Clifton, Karachi]',
  phone: '[+92 21 35308112-13-14 (3 Lines)]',
  email: '[info@vshnews.tv]', website: '[www.vshnews.tv.]',
};
const defaultEntries: Entry[] = [
  { id: 1, description: 'Bank receipt — advertising revenue', code: '1010-001', debit: 250000, credit: 0 },
  { id: 2, description: 'Trade receivables — Pak Media Advertising', code: '1200-014', debit: 0, credit: 245000 },
  { id: 3, description: 'Advance received — airtime booking', code: '2100-003', debit: 0, credit: 5000 },
];
const descriptionOptions = [
  'Bank receipt — advertising revenue',
  'Trade receivables — Pak Media Advertising',
  'Advance received — airtime booking',
  'Advertising revenue — commercial airtime',
  'Production expense — studio and equipment',
  'Salary expense — staff payroll',
  'Travel expense — news coverage',
  'Utilities expense — electricity and internet',
];
type Details = typeof defaultDetails;
const money = (n: number) => n.toLocaleString('en-PK', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
function words(n: number): string {
  const small = ['Zero', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve', 'Thirteen', 'Fourteen', 'Fifteen', 'Sixteen', 'Seventeen', 'Eighteen', 'Nineteen'];
  const tens = ['', '', 'Twenty', 'Thirty', 'Forty', 'Fifty', 'Sixty', 'Seventy', 'Eighty', 'Ninety'];
  if (n < 20) return small[n];
  if (n < 100) return tens[Math.floor(n / 10)] + (n % 10 ? ` ${words(n % 10)}` : '');
  for (const [value, name] of [[1e9, 'Billion'], [1e6, 'Million'], [1000, 'Thousand'], [100, 'Hundred']] as const) {
    if (n >= value) return `${words(Math.floor(n / value))} ${name}${n % value ? ` ${words(n % value)}` : ''}`;
  }
  return '';
}
const inputClass = 'mt-2 min-h-11 w-full rounded-md border border-[#dedee3] bg-white px-3 text-sm text-slate-800 outline-none focus-visible:ring-2 focus-visible:ring-red-700';
function Field({ label, value, onChange, type = 'text' }: { label: string; value: string; onChange: (s: string) => void; type?: string }) {
  return <label className="block text-sm font-medium text-slate-600">{label}<input type={type} value={value} onChange={e => onChange(e.target.value)} className={inputClass} /></label>;
}
function loadDraft(): { details: Details; entries: Entry[]; fontSize: number } {
  try {
    const saved = JSON.parse(localStorage.getItem('vsh-receipt-draft') || 'null');
    if (saved && Array.isArray(saved.entries)) {
      const details = { ...defaultDetails, ...saved.details };
      const placeholders = {
        address: '[Company address, city, Pakistan]', phone: '[Company phone]',
        email: '[Company email]', website: '[Company website]',
      };
      for (const key of Object.keys(placeholders) as (keyof typeof placeholders)[]) {
        if (details[key] === placeholders[key]) details[key] = defaultDetails[key];
      }
      return { details, entries: saved.entries.slice(0, 4), fontSize: saved.fontSize === 12 ? 12 : 11 };
    }
  } catch { /* Storage may be disabled. */ }
  return { details: defaultDetails, entries: defaultEntries, fontSize: 11 };
}

export default function App() {
  const [draft] = useState(loadDraft);
  const [details, setDetails] = useState(draft.details);
  const [entries, setEntries] = useState(draft.entries);
  const [fontSize, setFontSize] = useState(draft.fontSize);
  const [tab, setTab] = useState('Details');
  const [notice, setNotice] = useState('');
  const [printedAt, setPrintedAt] = useState(new Date());
  const [scale, setScale] = useState(.85);
  const [fit, setFit] = useState(true);
  const previewRef = useRef<HTMLDivElement>(null);
  const debit = entries.reduce((sum, e) => sum + e.debit, 0);
  const credit = entries.reduce((sum, e) => sum + e.credit, 0);
  const balanced = Math.abs(debit - credit) < .005;
  const paisa = Math.round(debit * 100) % 100;
  const amountWords = `Pakistani Rupees ${words(Math.floor(debit))}${paisa ? ` and ${words(paisa)} Paisa` : ''} Only`;
  const timestamp = printedAt.toLocaleString('en-GB', { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', second: '2-digit' });
  const formattedDate = details.date ? new Date(`${details.date}T12:00:00`).toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }) : '—';
  useEffect(() => {
    const node = previewRef.current;
    if (!node || !fit) return;
    const observer = new ResizeObserver(([entry]) => setScale(Math.min(.94, (entry.contentRect.width - 48) / 794)));
    observer.observe(node);
    return () => observer.disconnect();
  }, [fit]);
  useEffect(() => {
    if (!notice) return;
    const timeout = window.setTimeout(() => setNotice(''), 4000);
    return () => window.clearTimeout(timeout);
  }, [notice]);
  const update = (key: keyof Details, value: string) => setDetails(d => ({ ...d, [key]: value }));
  function save() {
    try { localStorage.setItem('vsh-receipt-draft', JSON.stringify({ details, entries, fontSize })); setNotice('Draft saved on this device. No accounting records have been posted.'); }
    catch { setNotice('Storage is unavailable. Please export a copy instead.'); }
  }
  function exportVoucher(print: boolean) {
    const paper = document.getElementById('voucher-paper');
    if (!paper) return;
    const now = new Date();
    setPrintedAt(now);
    const clone = paper.cloneNode(true) as HTMLElement;
    const stamp = clone.querySelector('[data-timestamp]');
    if (stamp) stamp.textContent = now.toLocaleString('en-GB');
    const styles = [...document.querySelectorAll('style, link[rel="stylesheet"]')].map(node => node.outerHTML).join('');
    const html = `<!doctype html><html><head><meta charset="utf-8"><title>Receipt Voucher</title>${styles}<style>@page{size:A4;margin:0}html,body{margin:0;background:white!important}#voucher-paper{width:210mm!important;height:297mm!important;box-shadow:none!important;margin:0 auto;print-color-adjust:exact;-webkit-print-color-adjust:exact}</style></head><body>${clone.outerHTML}</body></html>`;
    if (print) {
      const popup = window.open('', '_blank');
      if (!popup) { setNotice('Please allow pop-ups to open the print / PDF dialog.'); return; }
      popup.document.open(); popup.document.write(html); popup.document.close();
      popup.onload = async () => {
        await popup.document.fonts.ready;
        await Promise.all([...popup.document.images].map(img => img.decode().catch(() => undefined)));
        popup.focus(); popup.print();
      };
    } else {
      const url = URL.createObjectURL(new Blob([html], { type: 'text/html' }));
      const link = document.createElement('a');
      link.href = url; link.download = 'VSH-Receipt-Voucher.html'; link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      setNotice('Voucher exported as HTML. Use Print / PDF for a PDF copy.');
    }
  }
  const detailFields: [string, keyof Details][] = [
    ['Voucher number', 'voucher'], ['Voucher date', 'date'], ['Cheque number', 'cheque'],
    ['Payee', 'party'], ['Particulars', 'particulars'],
  ];
  const companyFields: [string, keyof Details][] = [
    ['Office address', 'address'], ['Phone', 'phone'], ['Email', 'email'], ['Website', 'website'],
  ];
  return <div className="min-h-screen overflow-x-hidden bg-[#f4f4f6] font-sans text-[#25242b]">
    <header className="border-b border-[#e2e2e6] bg-white">
      <div className="mx-auto flex min-h-20 max-w-[1600px] flex-wrap items-center justify-between gap-4 px-6 py-4 lg:px-9">
        <div className="flex items-center gap-4"><div className="flex h-11 w-11 items-center justify-center rounded-lg bg-[#b91c1c] text-lg font-extrabold italic text-white">V.</div><div><div className="text-base font-semibold tracking-tight">VSH <span className="font-normal text-slate-600">Finance</span></div><div className="mt-0.5 text-xs text-slate-600">CORPORATE ACCOUNTING</div></div><div className="mx-3 hidden h-8 border-l border-[#e3e3e8] md:block" /><span className="hidden text-sm text-slate-600 md:block">Visionary Baluchistan Media Corporation</span></div>
        <div className="flex items-center gap-3"><span className="rounded-md border border-[#e5dfce] bg-[#faf8f1] px-2.5 py-1 text-xs font-medium text-[#76601d]">LOCAL WORKSPACE</span><span className="flex h-9 w-9 items-center justify-center rounded-full bg-[#eeebeb] text-xs font-semibold">FA</span></div>
      </div>
    </header>
    <main className="mx-auto max-w-[1600px] px-5 py-6 lg:px-9">
      <div className="mb-6 flex items-center gap-2 text-xs text-slate-600"><span>Finance workspace</span><Icon name="chevron" /><span>Vouchers</span><Icon name="chevron" /><span className="font-medium text-[#a31d1d]">Receipt voucher</span></div>
      <div className="mb-7 flex flex-wrap items-center justify-between gap-4">
        <div><div className="flex items-center gap-3"><h1 className="text-[28px] font-semibold tracking-[-1px]">Receipt voucher</h1><span className="rounded-md border border-[#e0e0e5] bg-white px-2 py-1 text-xs font-medium text-slate-600">DRAFT</span></div><p className="mt-2 text-sm text-slate-600">Precision in every entry. Confidence in every record.</p></div>
        <div className="flex flex-wrap gap-2"><button onClick={save} className="flex min-h-11 items-center gap-2 rounded-md border border-[#dcdce2] bg-white px-4 text-sm font-medium hover:bg-slate-50 focus-visible:ring-2"><Icon name="save" />Save draft</button><button onClick={() => exportVoucher(false)} className="flex min-h-11 items-center gap-2 rounded-md border border-[#dcdce2] bg-white px-4 text-sm font-medium hover:bg-slate-50 focus-visible:ring-2"><Icon name="download" />Export</button><button onClick={() => exportVoucher(true)} className="flex min-h-11 items-center gap-2 rounded-md bg-[#b91c1c] px-5 text-sm font-medium text-white shadow-sm hover:bg-[#991b1b] focus-visible:ring-2 focus-visible:ring-red-800"><Icon name="print" />Print / PDF</button></div>
      </div>
      <div className="grid items-start gap-6 lg:grid-cols-[300px_minmax(0,1fr)] xl:grid-cols-[320px_minmax(0,1fr)]">
        <aside className="min-w-0 overflow-hidden rounded-xl border border-[#dedee5] bg-white">
          <div className="border-b border-[#e7e7eb] p-5"><h2 className="font-semibold">Voucher settings</h2><p className="mt-1.5 text-sm text-slate-600">Changes appear instantly in preview.</p></div>
          <div role="tablist" aria-label="Voucher settings" className="flex border-b border-[#e7e7eb] px-4">{['Details', 'Entries', 'Company'].map(t => <button role="tab" aria-selected={tab === t} key={t} onClick={() => setTab(t)} className={`min-h-12 flex-1 border-b-2 text-sm font-medium focus-visible:ring-2 ${tab === t ? 'border-[#b91c1c] text-[#b91c1c]' : 'border-transparent text-slate-600'}`}>{t}</button>)}</div>
          <div className="space-y-5 p-5">
            <label className="block text-sm font-medium text-slate-600">Document font size
              <select aria-label="Document font size" value={fontSize} onChange={e => setFontSize(Number(e.target.value))} className={inputClass}>
                <option value={11}>11 pt — Compact</option><option value={12}>12 pt — Standard</option>
              </select>
            </label>
            {tab === 'Details' && <>{detailFields.map(([label, key]) => <Field key={key} label={label} value={details[key]} type={key === 'date' ? 'date' : 'text'} onChange={v => update(key, v)} />)}<div className="rounded-md border border-[#e8e2d2] bg-[#fcfaf4] p-3 text-sm leading-6 text-[#71613a]">Currency <strong className="float-right font-semibold">PKR</strong><p className="mt-1 text-xs">Pakistani Rupee · 2 decimal places</p></div></>}
            {tab === 'Company' && <><p className="text-sm leading-6 text-slate-600">Contact fields are placeholders. Replace them with verified company details before issuing.</p>{companyFields.map(([label, key]) => <Field key={key} label={label} value={details[key]} onChange={v => update(key, v)} />)}<p className="rounded-lg bg-slate-50 p-3 text-xs leading-5 text-slate-600">Your supplied company logo appears in the header. The camel and company name form a subtle 6% background watermark, included in print and export.</p></>}
            {tab === 'Entries' && <><p className="text-sm leading-6 text-slate-600">Debit and credit must balance. Up to four entries fit this A4 template.</p>{entries.map((entry, i) => <div key={entry.id} className="space-y-3 rounded-lg border border-[#e3e3e8] p-3"><div className="flex items-center justify-between"><span className="text-xs font-semibold text-slate-600">ENTRY {String(i + 1).padStart(2, '0')}</span><button aria-label={`Remove entry ${i + 1}`} onClick={() => setEntries(es => es.filter(e => e.id !== entry.id))} className="flex h-11 w-11 items-center justify-center rounded text-red-700 hover:bg-red-50 focus-visible:ring-2"><Icon name="trash" /></button></div>
              <label className="block text-sm font-medium text-slate-600">Description
                <input aria-label={`Entry ${i + 1} description`} list={`descriptions-${entry.id}`} autoComplete="off" placeholder="Type to find a category…" value={entry.description} onChange={event => { const value = event.target.value.slice(0, 100); setEntries(es => es.map(e => e.id === entry.id ? { ...e, description: value } : e)); }} className={inputClass} />
                <datalist id={`descriptions-${entry.id}`}>{descriptionOptions.map(option => <option key={option} value={option} />)}</datalist>
              </label>
              <p className="text-xs leading-5 text-slate-600">Search a category or enter your own description.</p>
              {(['code', 'debit', 'credit'] as const).map(key => <Field key={key} label={key === 'code' ? 'Account code' : key.charAt(0).toUpperCase() + key.slice(1)} value={String(entry[key])} type={key === 'debit' || key === 'credit' ? 'number' : 'text'} onChange={value => setEntries(es => es.map(e => e.id === entry.id ? { ...e, [key]: key === 'debit' || key === 'credit' ? Math.min(999999999, Math.max(0, Math.round((Number(value) || 0) * 100) / 100)) : value.slice(0, 100) } : e))} />)}
            </div>)}<button disabled={entries.length >= 4} onClick={() => setEntries(es => [...es, { id: Date.now(), description: '', code: '', debit: 0, credit: 0 }])} className="flex min-h-11 w-full items-center justify-center gap-2 rounded-md border border-dashed border-[#d0ccd0] text-sm text-[#b91c1c] disabled:cursor-not-allowed disabled:text-slate-600 focus-visible:ring-2"><Icon name="plus" />Add entry</button></>}
          </div>
          <div className="border-t border-[#e7e7eb] bg-[#fafafa] p-5"><div className="flex items-center justify-between text-sm"><span className="text-slate-600">Entry validation</span><span className={`flex items-center gap-1.5 font-medium ${balanced ? 'text-emerald-800' : 'text-red-700'}`}><Icon name={balanced ? 'check' : 'file'} />{balanced ? 'Balanced' : 'Unbalanced'}</span></div><p className="mt-2 text-xs leading-5 text-slate-600">{balanced ? 'Total debits equal total credits.' : `Difference: PKR ${money(Math.abs(debit - credit))}`}</p></div>
        </aside>
        <section className="min-w-0 overflow-hidden rounded-xl border border-[#dedee5] bg-[#eaeaec]">
          <div className="flex min-h-14 flex-wrap items-center justify-between gap-2 border-b border-[#dedee5] bg-white px-5"><span className="flex items-center gap-2 text-xs font-semibold tracking-[1.3px] text-slate-600"><span className="h-1.5 w-1.5 rounded-full bg-[#b91c1c]" />DOCUMENT PREVIEW</span><span className="text-xs text-slate-600">A4 portrait <span className="mx-2 text-slate-600">/</span> 210 × 297 mm</span></div>
          <div ref={previewRef} className="overflow-x-auto py-7">
            <div className="mx-auto" style={{ width: 794 * scale, height: 1123 * scale }}>
              <div style={{ width: 794, height: 1123, transform: `scale(${scale})`, transformOrigin: 'top left' }}>
                <article id="voucher-paper" style={{ '--voucher-font': `${fontSize}pt` } as React.CSSProperties} className="relative isolate flex h-[1123px] w-[794px] flex-col overflow-hidden bg-white px-[54px] pt-10 pb-7 font-sans text-[#26262d] shadow-[0_4px_24px_#20202c12] [&_dl]:text-[length:var(--voucher-font)] [&_td]:text-[length:var(--voucher-font)] [&_[data-body]]:text-[length:var(--voucher-font)]">
                  <div className="pointer-events-none absolute inset-0 -z-10 flex items-center justify-center opacity-[0.06]"><Logo watermark /></div>
                  <header className="flex items-center justify-between gap-4 border-b border-[#d4af37] pb-3">
                    <div className="min-w-0"><p className="mb-2 text-xs font-semibold tracking-[2.4px] text-[#b91c1c]">VISION. VOICE. CREDIBILITY.</p><h2 className="whitespace-nowrap text-[18px] leading-[1.4] font-bold tracking-[-.5px]">Visionary Baluchistan Media Corporation (Pvt) Ltd</h2><p className="mt-2 text-sm font-medium tracking-[1.5px] text-slate-600">(VSH NEWS TV)</p></div><Logo />
                  </header>
                  <div className="mt-3 self-center"><h3 className="px-9 py-2 text-center text-xl font-bold tracking-[4px] text-[#b91c1c]">RECEIPT VOUCHER</h3></div>
                  <div className="mt-3 flex justify-end">
                    <dl className="grid max-w-[390px] grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-1.5 border-r-2 border-[#d4af37] pr-3 text-sm">
                      {[['Voucher No', details.voucher], ['Date', formattedDate], ['Cheque No', details.cheque || '—']].map(([key, value]) => <div key={key} className="contents"><dt className="text-slate-600">{key}</dt><dd className={`break-words font-medium ${key === 'Voucher No' ? 'text-[#b91c1c]' : ''}`}>{value}</dd></div>)}
                    </dl>
                  </div>
                  <div data-body className="mt-3 grid grid-cols-[90px_minmax(0,1fr)] gap-x-3 gap-y-2 py-3 text-sm"><span className="font-medium text-slate-600">Payee</span><span className="break-words font-semibold">{details.party || '—'}</span><span className="font-medium text-slate-600">Particulars</span><span className="break-words leading-6">{details.particulars || '—'}</span></div>
                  <div className="mt-3">
                    <table className="w-full table-fixed border-collapse text-sm"><colgroup><col className="w-[44%]" /><col className="w-[18%]" /><col className="w-[19%]" /><col className="w-[19%]" /></colgroup>
                      <thead className="border-b border-[#d4af37] text-[#991b1b]"><tr>{['Description', 'Account Code', 'Debit', 'Credit'].map((h, i) => <th key={h} className={`px-3 py-3 text-xs font-semibold ${i > 1 ? 'text-right' : 'text-left'}`}>{h}{i > 1 && <span className="ml-1 font-normal">(PKR)</span>}</th>)}</tr></thead>
                      <tbody>{entries.map(entry => <tr key={entry.id}><td className="px-3 py-3 leading-6 break-words">{entry.description || '—'}</td><td className="px-3 py-3 text-xs break-words text-slate-600">{entry.code || '—'}</td><td className="px-3 py-3 text-right text-sm tabular-nums">{entry.debit ? money(entry.debit) : '—'}</td><td className="px-3 py-3 text-right text-sm tabular-nums">{entry.credit ? money(entry.credit) : '—'}</td></tr>)}</tbody>
                      <tfoot className="border-t border-[#d4af37] font-bold"><tr><td colSpan={2} className="px-3 py-3 text-xs tracking-[1px]">TOTAL AMOUNT</td><td className="px-3 py-3 text-right text-[#991b1b] tabular-nums">{money(debit)}</td><td className="px-3 py-3 text-right text-[#991b1b] tabular-nums">{money(credit)}</td></tr></tfoot>
                    </table>
                  </div>
                  <div className="mt-4 border-l-[3px] border-l-[#d4af37] px-4 py-2"><p className="text-xs font-semibold tracking-[1px] text-slate-600">AMOUNT IN WORDS</p><p data-body className="mt-2 text-sm leading-6 font-medium">{amountWords}</p></div>
                  <div className="mt-auto min-h-[130px] content-end pt-6"><div className="grid grid-cols-4 gap-5">{['Prepared By', 'Checked By', 'Approved By', 'Received By'].map(label => <div key={label} className="border-t border-[#b9bac3] pt-3 text-center"><p className="text-xs font-semibold">{label}</p></div>)}</div></div>
                  <footer className="mt-5 border-t border-[#d4af37] pt-3 text-center"><p className="text-xs leading-5 text-slate-600">{details.address}</p><p className="mt-1 text-xs leading-5 text-slate-600">{details.phone} <span className="mx-2">|</span> {details.email} <span className="mx-2">|</span> {details.website}</p><div className="mt-3 flex items-center justify-between border-t border-[#e7e7eb] pt-3 text-xs text-slate-600"><span>Printed: <span data-timestamp>{timestamp}</span></span><span>System Generated Voucher</span><span>Page 1 of 1</span></div></footer>
                  <div className="absolute inset-x-0 bottom-0 flex h-1.5"><div className="w-3/4 bg-[#b91c1c]" /><div className="flex-1 bg-[#d4af37]" /></div>
                </article>
              </div>
            </div>
          </div>
          <div className="flex min-h-14 items-center justify-between border-t border-[#dedee5] bg-white px-5 text-xs text-slate-600"><span>Page 1 of 1</span><div className="flex items-center gap-3"><button aria-label="Zoom out" onClick={() => { setFit(false); setScale(s => Math.max(.3, s - .1)); }} className="h-11 w-11 rounded text-xl hover:bg-slate-100 focus-visible:ring-2">−</button><span className="w-10 text-center tabular-nums">{Math.round(scale * 100)}%</span><button aria-label="Zoom in" onClick={() => { setFit(false); setScale(s => Math.min(1.3, s + .1)); }} className="h-11 w-11 rounded text-xl hover:bg-slate-100 focus-visible:ring-2">+</button><button aria-pressed={fit} onClick={() => setFit(true)} className="min-h-11 rounded px-2 font-medium hover:bg-slate-100 focus-visible:ring-2">Fit page</button></div><span className="hidden md:block">Print-ready A4</span></div>
        </section>
      </div>
      <p className="mt-5 text-center text-xs leading-5 text-slate-600">Local draft preview · Not posted to a ledger · Review and authorize before issue</p>
    </main>
    {notice && <div role="status" className="fixed right-5 bottom-5 z-50 max-w-sm rounded-lg border border-[#e0d0b5] bg-white p-4 text-sm leading-6 shadow-xl">{notice}</div>}
  </div>;
}
