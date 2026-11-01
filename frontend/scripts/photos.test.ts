import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'

// The credits live with the backend (they are stored in the database); the image files live in public/photos.
const credits = join(import.meta.dirname, '../../backend/scripts/data/photos.json')
const photoDir = join(import.meta.dirname, '../public/photos')

describe.skipIf(!existsSync(credits))('attraction photos', () => {
  const entries = Object.keys(JSON.parse(readFileSync(credits, 'utf8')) as Record<string, unknown>)

  it('has an image file for every credited photo', () => {
    for (const slug of entries) {
      const file = join(photoDir, `${slug}.jpg`)
      expect(existsSync(file), `${slug}.jpg is missing`).toBe(true)
      expect(readFileSync(file).subarray(0, 3).toString('hex'), `${slug}.jpg is not a JPEG`).toBe('ffd8ff')
    }
  })

  it('has no image without a credit', () => {
    const orphans = readdirSync(photoDir).filter((name) => !entries.includes(name.replace(/\.jpg$/, '')))
    expect(orphans).toEqual([])
  })

  it('keeps every image small enough for a card', () => {
    for (const name of readdirSync(photoDir)) {
      expect(statSync(join(photoDir, name)).size, name).toBeLessThan(600 * 1024)
    }
  })
})
