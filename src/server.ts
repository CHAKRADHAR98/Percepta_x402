import express from 'express';
import cors from 'cors';
import dotenv from 'dotenv';
import { v4 as uuidv4 } from 'uuid';
import { SolanaPaymentVerifier } from './services/solana';
import { PipelineBridge } from './services/pipeline';
import { X402Middleware } from './middleware/x402';
import { ProcessVideoRequest } from './types';

dotenv.config();

const app = express();
const PORT = process.env.PORT || 3000;

// Middleware
app.use(cors());
app.use(express.json());

// Initialize services
const solanaVerifier = new SolanaPaymentVerifier(
  process.env.SOLANA_RPC_URL!,
  process.env.RECIPIENT_WALLET!,
  process.env.USDC_MINT_DEVNET!
);

const pipelineBridge = new PipelineBridge(process.env.PYTHON_API_URL!);

const x402 = new X402Middleware(
  solanaVerifier,
  parseInt(process.env.PRICE_PER_VIDEO_MINUTE || '100000')
);

// ============================================================================
// Routes
// ============================================================================

// Health check
app.get('/health', async (req, res) => {
  const pythonHealthy = await pipelineBridge.healthCheck();
  
  res.json({
    status: 'ok',
    timestamp: new Date().toISOString(),
    services: {
      typescript: 'healthy',
      python: pythonHealthy ? 'healthy' : 'unhealthy',
      solana: 'connected'
    }
  });
});

// Get pricing
app.get('/pricing', (req, res) => {
  const pricePerMinute = parseInt(process.env.PRICE_PER_VIDEO_MINUTE || '100000');
  
  res.json({
    price_per_minute_usdc: pricePerMinute / 1000000,
    price_per_minute_micro_usdc: pricePerMinute,
    token: 'USDC',
    network: 'solana-devnet',
    recipient: process.env.RECIPIENT_WALLET
  });
});

// Get video metadata (for price calculation)
app.post('/video-metadata', async (req, res) => {
  try {
    const { video_url } = req.body;

    if (!video_url) {
      return res.status(400).json({ error: 'video_url is required' });
    }

    const metadata = await pipelineBridge.getVideoMetadata(video_url);
    const durationMinutes = metadata.duration_seconds / 60;
    const price = x402.calculatePrice(durationMinutes);

    res.json({
      ...metadata,
      duration_minutes: durationMinutes,
      estimated_price_micro_usdc: price,
      estimated_price_usdc: price / 1000000
    });

  } catch (error) {
    console.error('Error getting video metadata:', error);
    res.status(500).json({
      error: 'Failed to get video metadata',
      details: error instanceof Error ? error.message : 'Unknown error'
    });
  }
});

// Main processing endpoint (x402 protected)
app.post('/process-video', x402.middleware(), async (req, res) => {
  const jobId = uuidv4();
  
  try {
    const request: ProcessVideoRequest = {
      video_url: req.body.video_url,
      task_type: req.body.task_type,
      task_category: req.body.task_category || 'General'
    };

    if (!request.video_url || !request.task_type) {
      return res.status(400).json({
        error: 'video_url and task_type are required'
      });
    }

    console.log(`\n${'='.repeat(70)}`);
    console.log(`🎬 NEW JOB: ${jobId}`);
    console.log(`${'='.repeat(70)}`);
    console.log(`📹 Video: ${request.video_url}`);
    console.log(`🎯 Task: ${request.task_type}`);
    console.log(`💳 Payment: ${(req as any).paymentSignature}`);
    console.log(`${'='.repeat(70)}\n`);

    // Process video with Python pipeline
    const result = await pipelineBridge.processVideo(request);

    if (!result.success) {
      return res.status(500).json({
        error: 'Processing failed',
        details: result.error,
        job_id: jobId
      });
    }

    console.log(`\n✅ Job ${jobId} completed successfully!\n`);

    res.json({
      success: true,
      job_id: jobId,
      ipfs_hash: result.ipfs_hash,
      quality_score: result.quality_score,
      trajectory_url: result.trajectory_url,
      metadata: result.metadata,
      payment_signature: (req as any).paymentSignature,
      explorer_url: `https://explorer.solana.com/tx/${(req as any).paymentSignature}?cluster=devnet`
    });

  } catch (error) {
    console.error(`❌ Job ${jobId} failed:`, error);
    res.status(500).json({
      error: 'Internal server error',
      job_id: jobId,
      details: error instanceof Error ? error.message : 'Unknown error'
    });
  }
});

// Get balance
app.get('/balance', async (req, res) => {
  try {
    const balance = await solanaVerifier.getBalance();
    res.json({
      balance_micro_usdc: balance,
      balance_usdc: balance / 1000000,
      wallet: process.env.RECIPIENT_WALLET
    });
  } catch (error) {
    res.status(500).json({
      error: 'Failed to get balance',
      details: error instanceof Error ? error.message : 'Unknown error'
    });
  }
});

// ============================================================================
// Start Server
// ============================================================================

app.listen(PORT, () => {
  console.log(`
${'='.repeat(70)}
🚀 PERCEPTA-AS-A-SERVICE
${'='.repeat(70)}

✅ TypeScript server running on port ${PORT}
🔗 Solana RPC: ${process.env.SOLANA_RPC_URL}
💰 Recipient: ${process.env.RECIPIENT_WALLET}
💵 Price: ${parseInt(process.env.PRICE_PER_VIDEO_MINUTE || '100000') / 1000000} USDC per minute

🐍 Python API: ${process.env.PYTHON_API_URL}

📚 Endpoints:
   GET  /health           - Health check
   GET  /pricing          - Get pricing info
   POST /video-metadata   - Get video duration & price
   POST /process-video    - Process video (x402 protected)
   GET  /balance          - Check USDC balance

${'='.repeat(70)}
  `);
});