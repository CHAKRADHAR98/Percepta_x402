export interface ProcessVideoRequest {
  video_url: string;
  task_type: string;
  task_category: string;
}

export interface PaymentRequirements {
  x402Version: number;
  scheme: string;
  network: string;
  paymentRequirements: Array<{
    recipient: string;
    amount: number;
    token: string;
    description: string;
  }>;
}

export interface X402Payment {
  x402Version: number;
  scheme: string;
  network: string;
  payload: {
    serializedTransaction: string;
  };
}

export interface ProcessingResult {
  success: boolean;
  ipfs_hash?: string;
  quality_score?: number;
  trajectory_url?: string;
  metadata?: any;
  error?: string;
}

export interface VideoMetadata {
  duration_seconds: number;
  fps: number;
  resolution: {
    width: number;
    height: number;
  };
}