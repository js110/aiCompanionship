import React, { useEffect, useRef } from 'react';
import { Track } from 'livekit-client';
import useLiveKit from '../hooks/useLiveKit';

interface LiveKitVoiceChatProps {
  livekitUrl: string;
  token?: string;
  onConnected?: () => void;
  onDisconnected?: () => void;
  onError?: (error: string) => void;
}

const LiveKitVoiceChat: React.FC<LiveKitVoiceChatProps> = ({
  livekitUrl,
  token,
  onConnected,
  onDisconnected,
  onError,
}) => {
  const {
    isConnected,
    isConnecting,
    error,
    localTracks,
    remoteTracks,
    connect,
    disconnect,
    toggleMicrophone,
    isMicrophoneEnabled,
  } = useLiveKit(livekitUrl, token);

  const localVideoRef = useRef<HTMLVideoElement>(null);
  const remoteAudioRef = useRef<HTMLAudioElement>(null);

  // 处理连接状态变化
  useEffect(() => {
    if (isConnected) {
      onConnected?.();
    } else if (!isConnecting && !error) {
      onDisconnected?.();
    }
  }, [isConnected, isConnecting, error, onConnected, onDisconnected]);

  // 处理错误
  useEffect(() => {
    if (error) {
      onError?.(error);
    }
  }, [error, onError]);

  // 处理本地视频轨道
  useEffect(() => {
    if (localVideoRef.current && localTracks.length > 0) {
      const videoTrack = localTracks.find(track => track.kind === Track.Kind.Video);
      if (videoTrack) {
        videoTrack.attach(localVideoRef.current);
      }
    }
  }, [localTracks]);

  // 处理远程音频轨道
  useEffect(() => {
    if (remoteAudioRef.current && remoteTracks.length > 0) {
      const audioTrack = remoteTracks.find(track => track.kind === Track.Kind.Audio);
      if (audioTrack) {
        audioTrack.attach(remoteAudioRef.current);
      }
    }
  }, [remoteTracks]);

  // 组件卸载时断开连接
  useEffect(() => {
    return () => {
      disconnect();
    };
  }, [disconnect]);

  return (
    <div className="livekit-voice-chat">
      {/* 隐藏的音频元素 */}
      <audio ref={remoteAudioRef} className="hidden" />
      
      {/* 连接状态显示 */}
      <div className="mb-4">
        <div className={`flex items-center space-x-2 px-4 py-2 rounded-lg ${
          isConnected 
            ? 'bg-green-50 border border-green-200' 
            : isConnecting 
              ? 'bg-yellow-50 border border-yellow-200'
              : 'bg-gray-50 border border-gray-200'
        }`}>
          <div className={`w-3 h-3 rounded-full ${
            isConnected 
              ? 'bg-green-500' 
              : isConnecting 
                ? 'bg-yellow-500 animate-pulse'
                : 'bg-gray-400'
          }`}></div>
          <span className={`text-sm font-medium ${
            isConnected 
              ? 'text-green-700' 
              : isConnecting 
                ? 'text-yellow-700'
                : 'text-gray-600'
          }`}>
            {isConnected ? '实时语音已连接' : isConnecting ? '正在连接...' : '语音未连接'}
          </span>
        </div>
        
        {error && (
          <div className="mt-2 p-2 bg-red-50 border border-red-200 rounded-lg">
            <p className="text-sm text-red-600">{error}</p>
          </div>
        )}
      </div>

      {/* 控制按钮 */}
      <div className="flex flex-wrap gap-3">
        {/* 连接/断开按钮 */}
        <button
          onClick={isConnected ? disconnect : connect}
          disabled={isConnecting}
          className={`flex items-center space-x-2 px-4 py-2 rounded-lg transition-all ${
            isConnected 
              ? 'bg-gradient-to-r from-red-100 to-pink-100 text-red-700 border border-red-200 hover:from-red-200 hover:to-pink-200' 
              : 'bg-gradient-to-r from-green-100 to-emerald-100 text-green-700 border border-green-200 hover:from-green-200 hover:to-emerald-200'
          } ${isConnecting ? 'opacity-50 cursor-not-allowed' : ''}`}
        >
          {isConnecting ? (
            <>
              <div className="w-4 h-4 border-2 border-current border-t-transparent rounded-full animate-spin"></div>
              <span className="text-sm font-medium">连接中...</span>
            </>
          ) : isConnected ? (
            <>
              <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M16 8l2-2m0 0l2-2m-2 2l-2-2m2 2l2 2M5 3a2 2 0 00-2 2v1c0 8.284 6.716 15 15 15h1a2 2 0 002-2v-3.28a1 1 0 00-.684-.948l-4.493-1.498a1 1 0 00-1.21.502l-1.13 2.257a11.042 11.042 0 01-5.516-5.517l2.257-1.128a1 1 0 00.502-1.21L9.228 3.683A1 1 0 008.279 3H5z" />
              </svg>
              <span className="text-sm font-medium">断开连接</span>
            </>
          ) : (
            <>
              <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 5a2 2 0 012-2h3.28a1 1 0 01.948.684l1.498 4.493a1 1 0 01-.502 1.21l-2.257 1.13a11.042 11.042 0 005.516 5.516l1.13-2.257a1 1 0 011.21-.502l4.493 1.498a1 1 0 01.684.949V19a2 2 0 01-2 2h-1C9.716 21 3 14.284 3 6V5z" />
              </svg>
              <span className="text-sm font-medium">连接语音</span>
            </>
          )}
        </button>

        {/* 麦克风切换按钮 */}
        {isConnected && (
          <button
            onClick={toggleMicrophone}
            className={`flex items-center space-x-2 px-4 py-2 rounded-lg transition-all ${
              isMicrophoneEnabled 
                ? 'bg-gradient-to-r from-green-100 to-emerald-100 text-green-700 border border-green-200 hover:from-green-200 hover:to-emerald-200' 
                : 'bg-gradient-to-r from-red-100 to-pink-100 text-red-700 border border-red-200 hover:from-red-200 hover:to-pink-200'
            }`}
          >
            {isMicrophoneEnabled ? (
              <>
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 11a7 7 0 01-7 7m0 0a7 7 0 01-7-7m7 7v4m0 0H8m4 0h4m-4-8a3 3 0 01-3-3V5a3 3 0 116 0v6a3 3 0 01-3 3z" />
                </svg>
                <span className="text-sm font-medium">麦克风已开启</span>
              </>
            ) : (
              <>
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5.586 15H4a1 1 0 01-1-1v-4a1 1 0 011-1h1.586l4.707-4.707C10.923 3.663 12 4.109 12 5v14c0 .891-1.077 1.337-1.707.707L5.586 15z" />
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17 14l2-2m0 0l2-2m-2 2l-2-2m2 2l2 2" />
                </svg>
                <span className="text-sm font-medium">麦克风已关闭</span>
              </>
            )}
          </button>
        )}
      </div>

      {/* 使用说明 */}
      <div className="mt-4 p-3 bg-blue-50 border border-blue-200 rounded-lg">
        <h4 className="text-sm font-medium text-blue-800 mb-2">实时语音对话说明：</h4>
        <ul className="text-xs text-blue-700 space-y-1">
          <li>• 点击"连接语音"开始实时语音对话</li>
          <li>• 连接后，麦克风会自动开启</li>
          <li>• 您可以随时切换麦克风状态</li>
          <li>• 说话时，AI会实时响应</li>
          <li>• 点击"断开连接"结束语音对话</li>
        </ul>
      </div>
    </div>
  );
};

export default LiveKitVoiceChat;
