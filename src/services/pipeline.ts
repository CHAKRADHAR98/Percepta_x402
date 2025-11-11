import axios from 'axios';
import { ProcessVideoRequest, ProcessingResult, VideoMetadata } from '../types';

export class PipelineBridge {
  private pythonApiUrl: string;

  constructor(pythonApiUrl: string) {
    this.pythonApiUrl = pythonApiUrl;
  }

  async getVideoMetadata(videoUrl: string): Promise<VideoMetadata> {
    try {
      const response = await axios.post(
        `${this.pythonApiUrl}/video-metadata`,
        { video_url: videoUrl },
        { timeout: 30000 }
      );

      return response.data;
    } catch (error) {
      console.error('Error getting video metadata:', error);
      throw new Error('Failed to fetch video metadata');
    }
  }

  async processVideo(request: ProcessVideoRequest): Promise<ProcessingResult> {
    try {
      console.log('🐍 Calling Python pipeline...');

      const response = await axios.post(
        `${this.pythonApiUrl}/process-video`,
        request,
        {
          timeout: 600000, // 10 minutes
          headers: {
            'Content-Type': 'application/json'
          }
        }
      );

      console.log('✅ Pipeline completed successfully');
      return response.data;

    } catch (error) {
      console.error('❌ Pipeline error:', error);
      
      if (axios.isAxiosError(error) && error.response) {
        return {
          success: false,
          error: error.response.data.detail || 'Pipeline processing failed'
        };
      }

      return {
        success: false,
        error: error instanceof Error ? error.message : 'Unknown pipeline error'
      };
    }
  }

  async healthCheck(): Promise<boolean> {
    try {
      const response = await axios.get(`${this.pythonApiUrl}/health`, {
        timeout: 5000
      });
      return response.status === 200;
    } catch (error) {
      return false;
    }
  }
}