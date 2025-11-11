const axios = require('axios');
const { Connection, Keypair, PublicKey, Transaction } = require('@solana/web3.js');
const { createTransferInstruction, getOrCreateAssociatedTokenAccount } = require('@solana/spl-token');
const fs = require('fs');

const API_URL = 'http://localhost:3000';
const USDC_MINT = new PublicKey('4zMMC9srt5Ri5X14GAgXhaHii3GnPAEERYPJgZJDncDU');

async function testFullFlow() {
  console.log('🧪 Testing Complete x402 Flow\n');

  // 1. Load payer wallet
  const payerData = JSON.parse(fs.readFileSync('./payer-wallet.json', 'utf-8'));
  const payer = Keypair.fromSecretKey(Uint8Array.from(payerData));
  const connection = new Connection('https://api.devnet.solana.com', 'confirmed');

  console.log(`💰 Payer: ${payer.publicKey.toBase58()}\n`);

  const videoUrl = 'YOUR_VIDEO_URL_HERE';
  const taskType = 'opening_bottle';

  // 2. Get metadata and price
  console.log('📊 Step 1: Getting video metadata...');
  const metadataRes = await axios.post(`${API_URL}/video-metadata`, {
    video_url: videoUrl
  });
  
  const metadata = metadataRes.data;
  console.log(`   Duration: ${metadata.duration_seconds}s`);
  console.log(`   Price: ${metadata.estimated_price_usdc} USDC\n`);

  // 3. Request processing (will get 402)
  console.log('📤 Step 2: Requesting processing (expecting 402)...');
  let paymentReqs;
  try {
    await axios.post(`${API_URL}/process-video`, {
      video_url: videoUrl,
      task_type: taskType,
      task_category: 'Household',
      expected_amount: metadata.estimated_price_micro_usdc
    });
  } catch (error) {
    if (error.response?.status === 402) {
      console.log('   ✅ Got 402 Payment Required\n');
      paymentReqs = error.response.data;
    } else {
      throw error;
    }
  }

  // 4. Create payment transaction
  console.log('🔐 Step 3: Creating payment transaction...');
  const recipient = new PublicKey(paymentReqs.paymentRequirements[0].recipient);
  const amount = paymentReqs.paymentRequirements[0].amount;

  const payerTokenAccount = await getOrCreateAssociatedTokenAccount(
    connection,
    payer,
    USDC_MINT,
    payer.publicKey
  );

  const recipientTokenAccount = await getOrCreateAssociatedTokenAccount(
    connection,
    payer,
    USDC_MINT,
    recipient
  );

  console.log(`   💰 From: ${payerTokenAccount.address.toBase58()}`);
  console.log(`   💰 To: ${recipientTokenAccount.address.toBase58()}`);
  console.log(`   💵 Amount: ${amount} micro-USDC`);

  // CRITICAL FIX: Get FRESH blockhash right before creating transaction
  const latestBlockhash = await connection.getLatestBlockhash('confirmed');
  
  const tx = new Transaction({
    feePayer: payer.publicKey,
    blockhash: latestBlockhash.blockhash,
    lastValidBlockHeight: latestBlockhash.lastValidBlockHeight
  });

  tx.add(
    createTransferInstruction(
      payerTokenAccount.address,
      recipientTokenAccount.address,
      payer.publicKey,
      amount
    )
  );

  // Sign transaction
  tx.sign(payer);
  console.log('   ✅ Transaction signed\n');

  // 5. Retry with payment
  console.log('💸 Step 4: Sending payment and retrying...');
  const paymentProof = {
    x402Version: 1,
    scheme: 'exact',
    network: 'solana-devnet',
    payload: {
      serializedTransaction: tx.serialize().toString('base64')
    }
  };

  const xPaymentHeader = Buffer.from(JSON.stringify(paymentProof)).toString('base64');

  const response = await axios.post(
    `${API_URL}/process-video`,
    {
      video_url: videoUrl,
      task_type: taskType,
      task_category: 'Household',
      expected_amount: metadata.estimated_price_micro_usdc
    },
    {
      headers: {
        'X-Payment': xPaymentHeader
      }
    }
  );

  console.log('\n✅ SUCCESS!\n');
  console.log('Results:', JSON.stringify(response.data, null, 2));
  console.log(`\n🔗 Explorer: ${response.data.explorer_url}`);
  console.log(`☁️  IPFS: ${response.data.trajectory_url}`);
}

testFullFlow().catch(console.error);