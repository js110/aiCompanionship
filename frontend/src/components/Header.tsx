import React from 'react'
import { Brain, Heart, Users } from 'lucide-react'

const Header: React.FC = () => {
  return (
    <header className="bg-white/90 backdrop-blur-sm border-b shadow-sm">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-16">
          <div className="flex items-center space-x-3">
            <div className="flex items-center justify-center w-10 h-10 bg-gradient-to-br from-blue-500 to-purple-600 rounded-xl">
              <Brain className="w-6 h-6 text-white" />
            </div>
            <div>
              <h1 className="text-2xl font-bold bg-gradient-to-r from-blue-600 to-purple-600 bg-clip-text text-transparent">
                AI Companion
              </h1>
              <p className="text-sm text-gray-500">智能陪伴助手 · 学习型AI伙伴</p>
            </div>
          </div>
          
          <div className="hidden md:flex items-center space-x-6">
            <div className="flex items-center space-x-2 text-gray-600">
              <Heart className="w-5 h-5 text-pink-500" />
              <span className="text-sm font-medium">情感陪伴</span>
            </div>
            <div className="flex items-center space-x-2 text-gray-600">
              <Brain className="w-5 h-5 text-blue-500" />
              <span className="text-sm font-medium">持续学习</span>
            </div>
            <div className="flex items-center space-x-2 text-gray-600">
              <Users className="w-5 h-5 text-green-500" />
              <span className="text-sm font-medium">拟人交互</span>
            </div>
          </div>
          
          <div className="flex items-center space-x-4">
            <div className="hidden sm:block">
              <div className="flex items-center space-x-2">
                <div className="w-2 h-2 bg-green-500 rounded-full animate-pulse"></div>
                <span className="text-sm text-gray-600">服务运行中</span>
              </div>
            </div>
            
            <button className="px-4 py-2 bg-gradient-to-r from-blue-500 to-blue-600 text-white rounded-lg hover:from-blue-600 hover:to-blue-700 transition-all text-sm font-medium shadow-sm">
              开始对话
            </button>
          </div>
        </div>
      </div>
    </header>
  )
}

export default Header