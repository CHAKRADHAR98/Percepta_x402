import { Request, Response, NextFunction } from 'express';
import { SolanaPaymentVerifier } from '../services/solana';
import { PaymentRequirements, X402Payment } from '../types';

export class X402Middleware {
  private verifier: SolanaPaymentVerifier;
  private pricePerMinute: number;

  constructor(verifier: SolanaPaymentVerifier, pricePerMinute: number) {
    this.verifier = verifier;
    this.pricePerMinute = pricePerMinute;
  }

  calculatePrice(durationMinutes: number): number {
    return Math.ceil(this.pricePerMinute * durationMinutes);
  }

  createPaymentRequirements(
    amount: number,
    recipient: string
  ): PaymentRequirements {
    return {
      x402Version: 1,
      scheme: 'exact',
      network: 'solana-devnet',
      paymentRequirements: [
        {
          recipient,
          amount,
          token: 'USDC',
          description: 'Video processing fee'
        }
      ]
    };
  }

  middleware() {
    return async (req: Request, res: Response, next: NextFunction) => {
      const xPaymentHeader = req.header('X-Payment');

      // Store expected amount in request for later verification
      if (req.body.expected_amount) {
        (req as any).expectedAmount = req.body.expected_amount;
      }

      // No payment header - return 402
      if (!xPaymentHeader) {
        console.log('📋 No payment provided, sending 402 Payment Required');
        
        const expectedAmount = (req as any).expectedAmount || this.pricePerMinute;
        
        const paymentRequirements = this.createPaymentRequirements(
          expectedAmount,
          process.env.RECIPIENT_WALLET!
        );

        return res.status(402).json(paymentRequirements);
      }

      // Payment provided - verify it
      try {
        console.log('💳 Payment provided, verifying...');

        const paymentData: X402Payment = JSON.parse(
          Buffer.from(xPaymentHeader, 'base64').toString('utf-8')
        );

        const expectedAmount = (req as any).expectedAmount || this.pricePerMinute;

        const verification = await this.verifier.verifyPayment(
          paymentData.payload.serializedTransaction,
          expectedAmount
        );

        if (!verification.valid) {
          console.log('❌ Payment verification failed:', verification.error);
          return res.status(402).json({
            error: 'Payment verification failed',
            details: verification.error
          });
        }

        console.log('✅ Payment verified!');
        console.log(`🔗 Transaction: ${verification.signature}`);

        // Store payment info in request
        (req as any).paymentSignature = verification.signature;
        (req as any).paidAmount = expectedAmount;

        // Add payment response header
        res.setHeader(
          'X-Payment-Response',
          Buffer.from(
            JSON.stringify({
              signature: verification.signature,
              amount: expectedAmount,
              token: 'USDC'
            })
          ).toString('base64')
        );

        next();
      } catch (error) {
        console.error('❌ Error processing payment:', error);
        return res.status(400).json({
          error: 'Invalid payment format',
          details: error instanceof Error ? error.message : 'Unknown error'
        });
      }
    };
  }
}