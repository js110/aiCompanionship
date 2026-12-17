import React, { useRef, useState } from 'react'
import { ArrowLeft, ImageIcon, Send, X, Loader2, Bot } from 'lucide-react'
import { api } from '../lib/api'

interface ImageChatProps {
  conversationId: string
  personaId: string
  onSent: () => void
  onBack: () => void
}

const ImageChat: React.FC<ImageChatProps> = ({ conversationId, personaId, onSent, onBack }) => {
  const [file, setFile] = useState<File | null>(null)
  const [previewUrl, setPreviewUrl] = useState<string>('')
  const [prompt, setPrompt] = useState('请描述这张图片，并和我聊聊它')
  const [reply, setReply] = useState('')
  const [isSending, setIsSending] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  const pickFile = (f: File | null) => {
    if (reply) setReply('')
    setError(null)
    if (!f) return
    if (!['image/jpeg', 'image/png', 'image/webp', 'image/gif'].includes(f.type)) {
      setError('仅支持 JPEG/PNG/WebP/GIF 格式')
      return
    }
    if (f.size > 8 * 1024 * 1024) {
      setError('图片不能超过 8MB')
      return
    }
    setFile(f)
    setPreviewUrl(URL.createObjectURL(f))
  }

  const clearFile = () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl)
    setFile(null)
    setPreviewUrl('')
  }

  const send = async () => {
    if (!file || isSending) return
    setIsSending(true)
    setError(null)
    setReply('')
    try {
      const result = await api.visionChat(file, prompt, conversationId, personaId)
      onSent()
      setReply(result.reply)
    } catch (e: any) {
      console.error('视觉对话失败:', e)
      setError(e?.response?.data?.detail ?? '发送失败，请检查后端服务与模型配置')
    } finally {
      setIsSending(false)
    }
  }

  return (
    <div className="h-full flex flex-col bg-white">
      <div className="flex items-center p-4 border-b">
        <button onClick={onBack} className="p-2 hover:bg-gray-100 rounded-lg transition-colors">
          <ArrowLeft className="w-5 h-5" />
        </button>
        <div className="flex items-center space-x-2 ml-4">
          <ImageIcon className="w-5 h-5 text-indigo-600" />
          <h2 className="font-semibold text-gray-800">看图聊天</h2>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        <div className="bg-indigo-50 border border-indigo-200 rounded-lg p-3">
          <p className="text-sm text-indigo-700">
            上传图片并提问，AI会结合当前人格风格回答（回复会记入对话记忆）。
          </p>
        </div>

        {/* 上传区 */}
        {previewUrl ? (
          <div className="relative rounded-lg overflow-hidden border">
            <img src={previewUrl} alt="预览" className="w-full max-h-56 object-contain bg-gray-50" />
            <button
              onClick={clearFile}
              className="absolute top-2 right-2 p-1.5 bg-white/90 rounded-full shadow hover:bg-white"
            >
              <X className="w-4 h-4 text-gray-600" />
            </button>
            <p className="px-3 py-1.5 text-xs text-gray-500 truncate">{file?.name}</p>
          </div>
        ) : (
          <button
            onClick={() => inputRef.current?.click()}
            className="w-full border-2 border-dashed border-gray-300 rounded-lg py-8 flex flex-col items-center hover:border-indigo-400 hover:bg-indigo-50/40 transition-all"
          >
            <ImageIcon className="w-8 h-8 text-gray-400 mb-2" />
            <span className="text-sm text-gray-500">点击选择图片</span>
            <span className="text-xs text-gray-400 mt-1">JPEG / PNG / WebP / GIF，≤8MB</span>
          </button>
        )}
        <input
          ref={inputRef}
          type="file"
          accept="image/jpeg,image/png,image/webp,image/gif"
          className="hidden"
          onChange={(e) => pickFile(e.target.files?.[0] ?? null)}
        />

        {/* 提问 */}
        <textarea
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          rows={2}
          placeholder="想问这张图的什么？"
          className="w-full p-3 border border-gray-200 rounded-lg resize-none focus:outline-none focus:ring-2 focus:ring-indigo-500"
        />

        {/* 回复 */}
        {(isSending || reply || error) && (
          <div
            className={`p-3 rounded-lg border ${
              error ? 'bg-red-50 border-red-200' : 'bg-green-50 border-green-100'
            }`}
          >
            <div className="flex items-center text-xs mb-1 text-gray-500">
              {error ? null : <Bot className="w-3 h-3 mr-1 text-green-600" />}
              {error ? '出错了' : 'AI说'}
            </div>
            {isSending ? (
              <div className="flex items-center text-sm text-gray-400">
                <Loader2 className="w-4 h-4 animate-spin mr-2" />
                看图中...
              </div>
            ) : error ? (
              <p className="text-sm text-red-600">{error}</p>
            ) : (
              <p className="text-sm text-gray-800 whitespace-pre-wrap">{reply}</p>
            )}
          </div>
        )}
      </div>

      <div className="p-4 border-t bg-gray-50">
        <button
          onClick={send}
          disabled={!file || isSending}
          className="w-full flex items-center justify-center space-x-2 py-2 px-4 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
        >
          {isSending ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
          <span>{isSending ? '发送中...' : '发送'}</span>
        </button>
      </div>
    </div>
  )
}

export default ImageChat
