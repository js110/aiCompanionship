const defaults: Record<string, string> = {
  persona_default: '0', persona_friend: '1', persona_energetic: '2',
  persona_advisor: '3', persona_calm: '4',
}

export const illustrations = ['雏菊', '晚霞', '晴空', '清风', '紫藤', '深海']
const key = (id: string) => 'companion.portrait.' + id

export function portraitFor(id: string, serverValue?: string | null) {
  if (serverValue) return serverValue
  const saved = localStorage.getItem(key(id))
  return saved && (/^[0-5]$/.test(saved) || /^data:image\/jpeg;base64,[a-zA-Z0-9+/]+=*$/.test(saved))
    ? saved : defaults[id] ?? '5'
}

export function savePortrait(id: string, portrait?: string) {
  if (!portrait || portrait === defaults[id]) localStorage.removeItem(key(id))
  else localStorage.setItem(key(id), portrait)
}

// Only the downsampled circle's bounding square is retained, without original EXIF data.
export async function readPortrait(file: File) {
  if (!['image/png', 'image/jpeg', 'image/webp'].includes(file.type) || file.size > 8 * 1024 * 1024) {
    throw new Error('请选择 8 MB 以内的 JPG、PNG 或 WebP 图片。')
  }
  const url = URL.createObjectURL(file)
  try {
    const image = new Image()
    image.src = url
    await image.decode()
    const { naturalWidth: w, naturalHeight: h } = image
    const side = Math.min(w, h)
    const canvas = document.createElement('canvas')
    canvas.width = canvas.height = 384
    const ctx = canvas.getContext('2d')!
    ctx.fillStyle = '#faf8ed'
    ctx.fillRect(0, 0, 384, 384)
    ctx.drawImage(image, (w - side) / 2, (h - side) / 2, side, side, 0, 0, 384, 384)
    return canvas.toDataURL('image/jpeg', 0.88)
  } catch {
    throw new Error('无法读取这张图片，请换一张试试。')
  } finally { URL.revokeObjectURL(url) }
}
