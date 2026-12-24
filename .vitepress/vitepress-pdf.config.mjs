import fs from 'node:fs'
import path from 'node:path'
import { defineUserConfig } from 'vitepress-export-pdf'

const root = process.cwd()

function chapterOrder(a, b) {
  const num = (f) => Number(/ch(\d+)/.exec(f)?.[1] ?? -1)
  return num(a) - num(b) || a.localeCompare(b)
}

function buildRouteOrder() {
  const routes = ['/README']
  const partDirs = fs
    .readdirSync(root)
    .filter((d) => /^part-\d/.test(d))
    .sort((a, b) => Number(/part-(\d+)/.exec(a)?.[1] ?? 0) - Number(/part-(\d+)/.exec(b)?.[1] ?? 0))

  for (const dir of partDirs) {
    const files = fs.readdirSync(path.join(root, dir)).filter((f) => f.endsWith('.md'))
    if (files.includes('README.md')) routes.push(`/${dir}/README`)
    for (const f of files.filter((f) => f !== 'README.md').sort(chapterOrder)) {
      routes.push(`/${dir}/${f.replace(/\.md$/, '')}`)
    }
  }

  for (const appendix of ['appendix-glossary', 'appendix-cheatsheets', 'appendix-exercises']) {
    routes.push(`/${appendix}`)
  }
  return routes
}

const routeOrder = buildRouteOrder()

function orderOf(pagePath) {
  const clean = String(pagePath).replace(/\/index\.html$/, '').replace(/\.html$/, '').replace(/\/$/, '')
  const exact = routeOrder.indexOf(clean)
  if (exact !== -1) return exact
  if (clean === '' || clean === '/') return routeOrder.indexOf('/README')
  const withReadme = routeOrder.indexOf(`${clean}/README`)
  if (withReadme !== -1) return withReadme
  return routeOrder.length + 1000
}

export default defineUserConfig({
  outFile: 'agentkit.pdf',
  outDir: 'dist-pdf',
  pdfOutlines: true,
  routePatterns: ['/**', '!/404.html'],
  sorter: (pageA, pageB) => orderOf(pageA.path) - orderOf(pageB.path),
  pdfOptions: {
    format: 'A4',
    printBackground: true,
    preferCSSPageSize: true,
    margin: {
      top: '16mm',
      bottom: '16mm',
      left: '14mm',
      right: '14mm',
    },
  },
  puppeteerLaunchOptions: {
    args: ['--no-sandbox', '--disable-setuid-sandbox'],
  },
})
