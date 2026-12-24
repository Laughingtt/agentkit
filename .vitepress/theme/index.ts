import DefaultTheme from 'vitepress/theme'
import '@fontsource/noto-sans-sc/400.css'
import '@fontsource/noto-sans-sc/700.css'
import './custom.css'

let overlay: HTMLDivElement | null = null

function closeLightbox() {
  if (!overlay) return
  overlay.remove()
  overlay = null
  document.body.style.overflow = ''
}

function openLightbox(src: string, alt: string) {
  closeLightbox()
  overlay = document.createElement('div')
  overlay.className = 'vp-lightbox'
  const img = document.createElement('img')
  img.src = src
  img.alt = alt || ''
  overlay.appendChild(img)
  overlay.addEventListener('click', closeLightbox)
  document.body.appendChild(overlay)
  document.body.style.overflow = 'hidden'
}

export default {
  extends: DefaultTheme,
  enhanceApp() {
    if (typeof window === 'undefined' || (window as any).__vpLightboxBound) return
    ;(window as any).__vpLightboxBound = true
    window.addEventListener('click', (e) => {
      const t = e.target as HTMLElement | null
      if (t && t.tagName === 'IMG' && t.closest('.vp-doc')) {
        e.preventDefault()
        const img = t as HTMLImageElement
        openLightbox(img.src, img.alt)
      }
    }, true)
    window.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') closeLightbox()
    })
  },
}
