import { execSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'

const root = process.cwd()
const outDir = path.join(root, 'dist-single')
const publicImagesDir = path.join(root, 'public', 'images')
const finalOutput = path.join(root, 'dist', 'presentazione.html')

const mimeTypes = {
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.gif': 'image/gif',
  '.svg': 'image/svg+xml',
  '.webp': 'image/webp',
}

console.log('Building Slidev bundle with vite-plugin-singlefile...')
execSync('pnpm exec slidev build --out dist-single --base ./', {
  stdio: 'inherit',
  env: { ...process.env, SINGLE_FILE: '1' },
})

const indexHtmlPath = path.join(outDir, 'index.html')
let html = fs.readFileSync(indexHtmlPath, 'utf8')

function walk(dir, base = '') {
  const entries = []
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const rel = base ? `${base}/${entry.name}` : entry.name
    const full = path.join(dir, entry.name)
    if (entry.isDirectory()) {
      entries.push(...walk(full, rel))
    } else {
      entries.push({ rel, full })
    }
  }
  return entries
}

// 1. Remove <link rel="preload" as="image" ...> tags
html = html.replace(/<link rel="preload" as="image"[^>]*>/g, '')

// 2. Clear Slidev slide-level images:[...] preload arrays so Slidev never runs new URL(dataUri, base)
html = html.replace(/images:\[(?:`[^`]*`|"[^"]*"|'[^']*'|,|\s)*\]/g, 'images:[]')

// 3. Inline all image references (new URL(`images/...`,import.meta.url).href, ./images/..., /images/...)
const images = walk(publicImagesDir)
let inlinedCount = 0

for (const { rel, full } of images) {
  const urlExprBt = `new URL(\`images/${rel}\`,import.meta.url).href`
  const urlExprDq = `new URL("images/${rel}",import.meta.url).href`
  const urlExprSq = `new URL('images/${rel}',import.meta.url).href`
  const relRef = `./images/${rel}`
  const absRef = `/images/${rel}`

  if (
    !html.includes(urlExprBt) &&
    !html.includes(urlExprDq) &&
    !html.includes(urlExprSq) &&
    !html.includes(relRef) &&
    !html.includes(absRef)
  ) {
    continue
  }

  const ext = path.extname(full).toLowerCase()
  const mime = mimeTypes[ext] || 'application/octet-stream'
  const b64 = fs.readFileSync(full).toString('base64')
  const dataUri = `data:${mime};base64,${b64}`

  html = html
    .split(urlExprBt).join(JSON.stringify(dataUri))
    .split(urlExprDq).join(JSON.stringify(dataUri))
    .split(urlExprSq).join(JSON.stringify(dataUri))
    .split(relRef).join(dataUri)
    .split(absRef).join(dataUri)
  inlinedCount++
}

fs.mkdirSync(path.dirname(finalOutput), { recursive: true })
fs.writeFileSync(finalOutput, html, 'utf8')
fs.rmSync(outDir, { recursive: true, force: true })

const sizeMB = (fs.statSync(finalOutput).size / (1024 * 1024)).toFixed(2)
console.log(`Done! Single HTML file written to ${path.relative(root, finalOutput)} (${sizeMB} MB, ${inlinedCount} images inlined).`)
