import { useState, useEffect, useCallback, useRef } from 'react';
import { Room, RoomEvent, Track, TrackPublication } from 'livekit-client';

interface UseLiveKitReturn {
  room: Room | null;
  isConnected: boolean;
  isConnecting: boolean;
  error: string | null;
  localTracks: Track[];
  remoteTracks: Track[];
  connect: () => Promise<void>;
  disconnect: () => void;
  toggleMicrophone: () => Promise<void>;
  isMicrophoneEnabled: boolean;
}

export const useLiveKit = (
  livekitUrl: string,
  token?: string
): UseLiveKitReturn => {
  const [room, setRoom] = useState<Room | null>(null);
  const [isConnected, setIsConnected] = useState(false);
  const [isConnecting, setIsConnecting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [localTracks, setLocalTracks] = useState<Track[]>([]);
  const [remoteTracks, setRemoteTracks] = useState<Track[]>([]);
  const [isMicrophoneEnabled, setIsMicrophoneEnabled] = useState(false);
  
  const roomRef = useRef<Room | null>(null);

  // 清理函数
  const cleanup = useCallback(() => {
    if (roomRef.current) {
      roomRef.current.disconnect();
      roomRef.current = null;
    }
    setRoom(null);
    setIsConnected(false);
    setLocalTracks([]);
    setRemoteTracks([]);
    setIsMicrophoneEnabled(false);
  }, []);

  // 连接到LiveKit房间
  const connect = useCallback(async () => {
    if (!livekitUrl || !token) {
      setError('LiveKit URL或Token未配置');
      return;
    }

    try {
      setIsConnecting(true);
      setError(null);
      
      // 清理之前的连接
      cleanup();
      
      // 创建新的Room实例
      const newRoom = new Room({
        adaptiveStream: true,
        dynacast: true,
      });
      
      roomRef.current = newRoom;
      setRoom(newRoom);
      
      // 监听事件
      newRoom.on(RoomEvent.Connected, () => {
        console.log('LiveKit房间已连接');
        setIsConnected(true);
        setIsConnecting(false);
        
        // 启用麦克风
        newRoom.localParticipant.setMicrophoneEnabled(true).then(() => {
          setIsMicrophoneEnabled(true);
        }).catch(err => {
          console.error('启用麦克风失败:', err);
        });
      });
      
      newRoom.on(RoomEvent.Disconnected, () => {
        console.log('LiveKit房间已断开');
        setIsConnected(false);
        setIsMicrophoneEnabled(false);
      });
      
      newRoom.on(RoomEvent.TrackSubscribed, (track: Track) => {
        console.log('订阅远程轨道:', track.sid);
        setRemoteTracks(prev => [...prev, track]);
      });
      
      newRoom.on(RoomEvent.TrackUnsubscribed, (track: Track) => {
        console.log('取消订阅远程轨道:', track.sid);
        setRemoteTracks(prev => prev.filter(t => t.sid !== track.sid));
      });
      
      newRoom.on(RoomEvent.LocalTrackPublished, (publication: TrackPublication) => {
        console.log('本地轨道已发布:', publication.trackSid);
        if (publication.track) {
          setLocalTracks(prev => [...prev, publication.track!]);
        }
      });
      
      newRoom.on(RoomEvent.LocalTrackUnpublished, (publication: TrackPublication) => {
        console.log('本地轨道已取消发布:', publication.trackSid);
        if (publication.track) {
          setLocalTracks(prev => prev.filter(t => t.sid !== publication.trackSid));
        }
      });
      
      // 连接到房间
      await newRoom.connect(livekitUrl, token);
      
    } catch (err) {
      console.error('连接LiveKit失败:', err);
      setError(err instanceof Error ? err.message : '连接失败');
      setIsConnecting(false);
      cleanup();
    }
  }, [livekitUrl, token, cleanup]);

  // 断开连接
  const disconnect = useCallback(() => {
    cleanup();
  }, [cleanup]);

  // 切换麦克风
  const toggleMicrophone = useCallback(async () => {
    if (!roomRef.current || !roomRef.current.localParticipant) {
      return;
    }

    try {
      const participant = roomRef.current.localParticipant;
      const currentlyEnabled = participant.isMicrophoneEnabled;
      
      await participant.setMicrophoneEnabled(!currentlyEnabled);
      setIsMicrophoneEnabled(!currentlyEnabled);
    } catch (err) {
      console.error('切换麦克风失败:', err);
      setError(err instanceof Error ? err.message : '切换麦克风失败');
    }
  }, []);

  // 组件卸载时清理
  useEffect(() => {
    return () => {
      cleanup();
    };
  }, [cleanup]);

  return {
    room,
    isConnected,
    isConnecting,
    error,
    localTracks,
    remoteTracks,
    connect,
    disconnect,
    toggleMicrophone,
    isMicrophoneEnabled,
  };
};

export default useLiveKit;
