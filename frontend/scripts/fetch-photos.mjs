// Downloads the attraction photos from Wikimedia Commons into public/photos/ and writes the
// credit data (author, licence, source page) the backend stores: ../backend/scripts/data/photos.json.
//
//   node scripts/fetch-photos.mjs            (run in frontend/; needs network, no dependencies)
//
// To add or change a photo: edit PICKS (slug -> Commons file title) and re-run. Only files whose licence
// is on the FREE list are accepted, so a non-reusable image cannot slip in by accident.
// Attractions that are missing here have no suitable photo on Commons and keep the placeholder.
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const here = path.dirname(fileURLToPath(import.meta.url))
const photoDir = path.join(here, '..', 'public', 'photos')
const dataFile = path.join(here, '..', '..', 'backend', 'scripts', 'data', 'photos.json')
const UA = 'wisata-planner-thesis/0.1 (rifqitaufiqurrohman1@gmail.com)'
const WIDTH = 960 // Commons only serves a fixed set of thumbnail widths

const PICKS = {
  'begonia-garden': 'File:Taman Begonia.jpg',
  'bosscha-observatory': 'File:Bosscha Observatory.jpg',
  'curug-cimahi': 'File:Curug Cimahi, 25-04-2015.jpg',
  'curug-tilu-leuwi-opat': 'File:Kesyahduan Curug Tilu Leuwi Opat Chandra Musliminnata.jpg',
  'de-ranch-lembang': 'File:Curious Lembang Horse.jpg',
  'dusun-bambu-family-leisure-park': 'File:Dusun Bambu.jpg',
  'farmhouse-susu-lembang': 'File:Waiting for Alice.jpg',
  'floating-market-lembang': 'File:Floating Market Lembang (27031698372).jpg',
  'ir-h-djuanda-forest-park': 'File:Jembatan gantung di Taman Hutan Raya Ir. H. Djuanda.jpg',
  'kampung-gajah-wonderland': 'File:Kampung Gajah Jalan Sersan Bajuri Bandung - panoramio.jpg',
  'maribaya-waterfall': 'File:Air Terjun Curug Omas Maribaya Lembang,10062017.jpg',
  'nuart-sculpture-park': 'File:NuArt Gallery Sculptre Park.jpg',
  'puspa-iptek-sundial': 'File:Science Center, Puspa Iptek, Kota Baru Parahyangan - panoramio (1).jpg',
  'situ-ciburuy': 'File:Situ Ciburuy scenery.jpg',
  'stone-garden-geopark-citatah': 'File:Stone Garden Citatah 04.jpg',
  'tangkuban-perahu': 'File:Panoramic View of Kawah Ratu Crater in Mt.Tangkuban Perahu.jpg',
}

const FREE = /^(CC0|CC BY(-SA)? [\d.]+|Public domain|PD)/i
const text = (html) =>
  (html ?? '')
    .replace(/<[^>]*>/g, ' ')
    .replace(/&amp;/g, '&')
    .replace(/\s+/g, ' ')
    .trim()
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

async function get(url, binary = false) {
  for (let attempt = 1; attempt <= 5; attempt++) {
    const res = await fetch(url, { headers: { 'User-Agent': UA } })
    if (res.status === 429 || res.status >= 500) {
      await sleep(2000 * attempt)
      continue
    }
    if (!res.ok) throw new Error(`${res.status} for ${url}`)
    return binary ? Buffer.from(await res.arrayBuffer()) : res.json()
  }
  throw new Error(`gave up on ${url}`)
}

async function describe(title) {
  const u = new URL('https://commons.wikimedia.org/w/api.php')
  Object.entries({
    action: 'query', format: 'json', titles: title, prop: 'imageinfo',
    iiprop: 'url|extmetadata|mime', iiurlwidth: WIDTH,
  }).forEach(([k, v]) => u.searchParams.set(k, v))
  const page = Object.values((await get(u)).query.pages)[0]
  const info = page.imageinfo?.[0]
  if (!info) throw new Error(`${title}: not found on Commons`)
  const meta = info.extmetadata
  const license = meta.LicenseShortName?.value ?? ''
  if (!FREE.test(license)) throw new Error(`${title}: licence "${license}" is not on the free list`)
  if (info.mime !== 'image/jpeg') throw new Error(`${title}: expected a JPEG, got ${info.mime}`)
  return {
    thumb: info.thumburl,
    entry: {
      commons_title: page.title.replace(/^File:/, ''),
      author: text(meta.Artist?.value).slice(0, 120) || 'Unknown author',
      license,
      license_url: meta.LicenseUrl?.value ?? null,
      source_url: info.descriptionurl,
    },
  }
}

fs.mkdirSync(photoDir, { recursive: true })
const out = {}
for (const [slug, title] of Object.entries(PICKS)) {
  const { thumb, entry } = await describe(title)
  const bytes = await get(thumb, true)
  fs.writeFileSync(path.join(photoDir, `${slug}.jpg`), bytes)
  out[slug] = entry
  console.log(`${slug.padEnd(34)} ${String(Math.round(bytes.length / 1024)).padStart(4)} KB  ${entry.license}  ${entry.author}`)
  await sleep(500)
}
fs.writeFileSync(dataFile, JSON.stringify(out, null, 2) + '\n')
console.log(`\n${Object.keys(out).length} photos -> ${path.relative(process.cwd(), photoDir)}, credits -> ${path.relative(process.cwd(), dataFile)}`)
