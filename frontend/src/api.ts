export interface Product {
  id: number; name: string; slug: string; category: string;
  price: number | null; old_price: number | null; stock: number; status: string;
  description: string; specs: Record<string, unknown>; warranty_months: number | null;
  image_url: string; featured: boolean;
}
export const API = '';
export const WA_NUMBER = '5547991794545';
export const waLink = (msg: string) => `https://wa.me/${WA_NUMBER}?text=${encodeURIComponent(msg)}`;

export const brl = (v: number | null | undefined) =>
  v == null ? 'Consultar' : v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });

export const CATEGORIES: { id: string; label: string }[] = [
  { id: '', label: 'Todos' },
  { id: 'console', label: 'Consoles' },
  { id: 'celular', label: 'Celulares' },
  { id: 'pc', label: 'PC Gamer' },
  { id: 'jogo', label: 'Jogos' },
  { id: 'acessorio', label: 'Acessórios' },
  { id: 'audio', label: 'Áudio' },
];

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
