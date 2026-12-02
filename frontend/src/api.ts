export interface Product {
  id: number; name: string; slug: string; category: string; subcategory: string;
  category_id: number | null;
  price: number | null; old_price: number | null; stock: number; status: string;
  description: string; specs: Record<string, unknown>; warranty_months: number | null;
  image_url: string; featured: boolean;
}
export interface Category {
  id: number; name: string; slug: string; parent_id: number | null;
  children: Category[];
}
export interface ServiceItem {
  id: number; name: string; device_type: string; price: number; active: boolean;
}
export interface CashEntry {
  id: number; kind: 'entrada' | 'saida'; origin: string; origin_id: number | null;
  amount: number; method: string; description: string; created_at: string | null;
}
export interface PrinterSettings {
  name: string; width_mm: number; auto_print: boolean; copies: number;
  qz_host: string; qz_port: number;
}
export interface Customer {
  id: number; name: string; phone: string; whatsapp: string; email: string;
  cpf: string; address: string;
}
export interface StoreSettings {
  name: string; whatsapp_number: string; whatsapp_display: string; email: string;
  address: string; cep: string; reference: string; hours: string;
  instagram: string; instagram_url: string; facebook_url: string;
  cnpj: string; welcome_message: string; since: string;
}
export const API = '';
export const WA_NUMBER = '5547991794545';
export const waLink = (msg: string) => `https://wa.me/${WA_NUMBER}?text=${encodeURIComponent(msg)}`;
/** Link de WhatsApp com o número da loja (v5: vem das configurações). */
export const waLinkFor = (number: string, msg: string) =>
  `https://wa.me/${(number || WA_NUMBER).replace(/\D/g, '')}?text=${encodeURIComponent(msg)}`;

/** Logo oficial da loja — PNG sem fundo em frontend/public/logo.png.
 * Servida localmente em /logo.png (o build do Vite copia public/ para o dist).
 * LOGO_URL_REMOTE é só o fallback documentado caso o arquivo local falte. */
export const LOGO_URL = '/logo.png';
export const LOGO_URL_REMOTE =
  'https://static.wixstatic.com/media/75b4df_5977ab2783064424b7cf120b71edfb36~mv2.jpeg/v1/fill/w_519,h_210,al_c,q_80,usm_0.66_1.00_0.01,enc_avif,quality_auto/75b4df_5977ab2783064424b7cf120b71edfb36~mv2.jpeg';

/** Dados da loja vindos do backend (v5, GET /api/store-settings). O objeto
 * STORE abaixo é só o fallback enquanto a API não responde — o site público
 * e a impressão da OS usam os dados editáveis no admin (aba Loja). */
export const STORE = {
  name: 'Oliveira Games e Telefonia',
  address: 'Travessa Guilherme Krieger Júnior, nº 20, sala 2 – Centro I, Brusque/SC',
  cep: 'CEP 88350-010',
  reference: 'Próximo à Lemus Calçados',
  whatsapp: '(47) 99179-4545',
  email: 'oliveirabqx1717@gmail.com',
  instagram: '@oliveirabqx',
  instagramUrl: 'https://www.instagram.com/oliveirabqx/',
  facebookUrl: 'https://www.facebook.com/profile.php?id=100043805220273',
  hours: 'Seg–sex 08–18h · Sáb 08–15h · Dom e feriados fechado',
  since: 'Desde 2012',
};

let _storeCache: StoreSettings | null = null;
let _storePromise: Promise<StoreSettings> | null = null;

/** Busca as configurações da loja (com cache). Falha => usa o fallback STORE. */
export function fetchStoreSettings(): Promise<StoreSettings> {
  if (_storeCache) return Promise.resolve(_storeCache);
  if (!_storePromise) {
    _storePromise = fetch(`${API}/api/store-settings`)
      .then(r => (r.ok ? r.json() : Promise.reject()))
      .then((d: StoreSettings) => { _storeCache = d; return d })
      .catch(() => {
        const fallback: StoreSettings = {
          name: STORE.name, whatsapp_number: WA_NUMBER, whatsapp_display: STORE.whatsapp,
          email: STORE.email, address: STORE.address, cep: STORE.cep,
          reference: STORE.reference, hours: STORE.hours, instagram: STORE.instagram,
          instagram_url: STORE.instagramUrl, facebook_url: STORE.facebookUrl,
          cnpj: '', welcome_message: '', since: STORE.since,
        };
        _storeCache = fallback;
        return fallback;
      });
  }
  return _storePromise;
}

export const brl = (v: number | null | undefined) =>
  v == null ? 'Consultar' : v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });

/** Fallback estático caso a API de categorias falhe (mesma taxonomia do seed). */
export const CATEGORIES_FALLBACK: Category[] = [
  { id: 1, name: 'Games', slug: 'games', parent_id: null, children: [
    { id: 5, name: 'Jogos', slug: 'jogos', parent_id: 1, children: [] },
    { id: 6, name: 'Acessórios', slug: 'acessorios', parent_id: 1, children: [] },
    { id: 7, name: 'Controles', slug: 'controles', parent_id: 1, children: [] },
    { id: 8, name: 'Consoles', slug: 'consoles', parent_id: 1, children: [] },
  ]},
  { id: 2, name: 'Celulares', slug: 'celulares', parent_id: null, children: [
    { id: 9, name: 'Novos', slug: 'novos', parent_id: 2, children: [] },
    { id: 10, name: 'Seminovos', slug: 'seminovos', parent_id: 2, children: [] },
    { id: 11, name: 'Carregadores', slug: 'carregadores', parent_id: 2, children: [] },
  ]},
  { id: 3, name: 'PC Gamer', slug: 'pc-gamer', parent_id: null, children: [
    { id: 12, name: 'Computadores', slug: 'computadores', parent_id: 3, children: [] },
    { id: 13, name: 'Acessórios', slug: 'acessorios-pc', parent_id: 3, children: [] },
  ]},
  { id: 4, name: 'Áudio', slug: 'audio', parent_id: null, children: [
    { id: 14, name: 'Caixas de som', slug: 'caixas-de-som', parent_id: 4, children: [] },
    { id: 15, name: 'Fones', slug: 'fones', parent_id: 4, children: [] },
    { id: 16, name: 'Outros', slug: 'outros-audio', parent_id: 4, children: [] },
  ]},
];

export async function fetchCategories(): Promise<Category[]> {
  try {
    const r = await fetch(`${API}/api/categories`);
    if (!r.ok) throw new Error();
    const data = await r.json();
    return data.length ? data : CATEGORIES_FALLBACK;
  } catch {
    return CATEGORIES_FALLBACK;
  }
}

export async function fetchProducts(params: Record<string, string> = {}): Promise<Product[]> {
  const q = new URLSearchParams(params).toString();
  const r = await fetch(`${API}/api/products${q ? '?' + q : ''}`);
  if (!r.ok) throw new Error('Falha ao carregar produtos');
  return r.json();
}

export function authHeaders(): Record<string, string> {
  const t = localStorage.getItem('og_token');
  return t ? { Authorization: `Bearer ${t}`, 'Content-Type': 'application/json' } : { 'Content-Type': 'application/json' };
}

export interface ImeiLookup {
  tac: string; brand: string; model: string; specs: string; source: string; manual_fill: boolean;
}

/** Decodifica um IMEI (admin/agente). 404 => TAC desconhecido, preencher manualmente. */
export async function lookupImei(imei: string): Promise<ImeiLookup> {
  const r = await fetch(`/api/admin/imei/lookup?imei=${encodeURIComponent(imei)}`, { headers: authHeaders() });
  const data = await r.json().catch(() => ({}));
  if (r.status === 404) {
    const err = new Error((data.detail && data.detail.detail) || data.detail || 'Aparelho não encontrado pelo IMEI — preencha marca e modelo manualmente.') as Error & { manualFill?: boolean };
    err.manualFill = true;
    throw err;
  }
  if (!r.ok) throw new Error(data.detail || 'Falha ao consultar o IMEI.');
  return data as ImeiLookup;
}

/** Tema claro/escuro: 'light' | 'dark' | '' (sistema). */
export type Theme = 'light' | 'dark';
export function initialTheme(): Theme {
  const saved = localStorage.getItem('og-theme');
  if (saved === 'light' || saved === 'dark') return saved;
  return window.matchMedia?.('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
}
export function applyTheme(theme: Theme) {
  document.documentElement.setAttribute('data-theme', theme);
  localStorage.setItem('og-theme', theme);
}

/** Hook: dados da loja (v5) com fallback para STORE enquanto carrega. */
import { useEffect, useState } from 'react';
export function useStoreSettings(): StoreSettings {
  const [s, setS] = useState<StoreSettings>(() => _storeCache || {
    name: STORE.name, whatsapp_number: WA_NUMBER, whatsapp_display: STORE.whatsapp,
    email: STORE.email, address: STORE.address, cep: STORE.cep,
    reference: STORE.reference, hours: STORE.hours, instagram: STORE.instagram,
    instagram_url: STORE.instagramUrl, facebook_url: STORE.facebookUrl,
    cnpj: '', welcome_message: '', since: STORE.since,
  });
  useEffect(() => { let live = true; fetchStoreSettings().then(d => { if (live) setS(d) }); return () => { live = false } }, []);
  return s;
}
