import { 
  Connection, 
  PublicKey, 
  Transaction,
  VersionedTransaction
} from '@solana/web3.js';
import { 
  TOKEN_PROGRAM_ID,
  getAssociatedTokenAddress 
} from '@solana/spl-token';

export class SolanaPaymentVerifier {
  private connection: Connection;
  private recipientWallet: PublicKey;
  private usdcMint: PublicKey;

  constructor(
    rpcUrl: string,
    recipientWallet: string,
    usdcMint: string
  ) {
    this.connection = new Connection(rpcUrl, 'confirmed');
    this.recipientWallet = new PublicKey(recipientWallet);
    this.usdcMint = new PublicKey(usdcMint);
  }

  async verifyPayment(
    serializedTx: string,
    expectedAmount: number
  ): Promise<{ valid: boolean; signature?: string; error?: string }> {
    try {
      console.log('🔍 Verifying payment...');

      // Decode transaction
      const txBuffer = Buffer.from(serializedTx, 'base64');
      const tx = Transaction.from(txBuffer);

      console.log('📝 Transaction decoded');

      // Get recipient's USDC token account
      const recipientTokenAccount = await getAssociatedTokenAddress(
        this.usdcMint,
        this.recipientWallet
      );

      console.log(`💰 Recipient token account: ${recipientTokenAccount.toBase58()}`);

      // Validate transaction instructions
      let validTransfer = false;
      let transferAmount = 0;

      for (const ix of tx.instructions) {
        if (ix.programId.equals(TOKEN_PROGRAM_ID)) {
          // SPL Token Transfer instruction layout:
          // [0] = instruction type (3 for Transfer)
          // [1-8] = amount (u64, little-endian)
          if (ix.data.length >= 9 && ix.data[0] === 3) {
            transferAmount = Number(ix.data.readBigUInt64LE(1));

            // Verify destination account
            if (ix.keys.length >= 2) {
              const destAccount = ix.keys[1].pubkey;
              if (
                destAccount.equals(recipientTokenAccount) &&
                transferAmount >= expectedAmount
              ) {
                validTransfer = true;
                console.log(`✅ Valid transfer: ${transferAmount} micro-USDC`);
                break;
              }
            }
          }
        }
      }

      if (!validTransfer) {
        return {
          valid: false,
          error: `Invalid transfer. Expected ${expectedAmount}, found ${transferAmount}`
        };
      }

      // Simulate transaction
      console.log('🧪 Simulating transaction...');
      const simulation = await this.connection.simulateTransaction(tx);

      if (simulation.value.err) {
        return {
          valid: false,
          error: `Simulation failed: ${JSON.stringify(simulation.value.err)}`
        };
      }

      console.log('✅ Simulation successful');

      // Submit transaction
      console.log('📤 Submitting transaction to Solana...');
      const signature = await this.connection.sendRawTransaction(txBuffer, {
        skipPreflight: false,
        preflightCommitment: 'confirmed'
      });

      console.log(`📝 Transaction submitted: ${signature}`);

      // Wait for confirmation
      console.log('⏳ Waiting for confirmation...');
      const confirmation = await this.connection.confirmTransaction(
        signature,
        'confirmed'
      );

      if (confirmation.value.err) {
        return {
          valid: false,
          error: `Transaction failed on-chain: ${JSON.stringify(confirmation.value.err)}`
        };
      }

      // Verify on-chain payment
      console.log('🔍 Verifying on-chain payment...');
      const confirmedTx = await this.connection.getTransaction(signature, {
        commitment: 'confirmed',
        maxSupportedTransactionVersion: 0
      });

      if (!confirmedTx) {
        return {
          valid: false,
          error: 'Could not fetch confirmed transaction'
        };
      }

      // Verify token balance changes
      const postTokenBalances = confirmedTx.meta?.postTokenBalances ?? [];
      const preTokenBalances = confirmedTx.meta?.preTokenBalances ?? [];

      let amountReceived = 0;
      for (let i = 0; i < postTokenBalances.length; i++) {
        const postBal = postTokenBalances[i];
        const preBal = preTokenBalances.find(
          (pre) => pre.accountIndex === postBal.accountIndex
        );

        const accountKey =
          confirmedTx.transaction.message.staticAccountKeys[postBal.accountIndex];

        if (accountKey && accountKey.equals(recipientTokenAccount)) {
          const postAmount = postBal.uiTokenAmount.amount;
          const preAmount = preBal?.uiTokenAmount.amount ?? '0';
          amountReceived = Number(postAmount) - Number(preAmount);
          break;
        }
      }

      if (amountReceived < expectedAmount) {
        return {
          valid: false,
          error: `Insufficient payment: received ${amountReceived}, expected ${expectedAmount}`
        };
      }

      console.log(`✅ Payment verified: ${amountReceived} micro-USDC received`);
      console.log(`🔗 https://explorer.solana.com/tx/${signature}?cluster=devnet`);

      return {
        valid: true,
        signature
      };

    } catch (error) {
      console.error('❌ Payment verification error:', error);
      return {
        valid: false,
        error: error instanceof Error ? error.message : 'Unknown error'
      };
    }
  }

  async getBalance(): Promise<number> {
    try {
      const recipientTokenAccount = await getAssociatedTokenAddress(
        this.usdcMint,
        this.recipientWallet
      );

      const balance = await this.connection.getTokenAccountBalance(
        recipientTokenAccount
      );

      return Number(balance.value.amount);
    } catch (error) {
      console.error('Error getting balance:', error);
      return 0;
    }
  }
}