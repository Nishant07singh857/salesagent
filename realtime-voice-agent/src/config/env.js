import dotenv from 'dotenv';
import path from 'path';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

dotenv.config({ path: path.join(__dirname, '../../.env') });

export const config = {
  PORT: process.env.PORT || 3000,
  HOST: process.env.HOST || '127.0.0.1',
  // Privacy: transcript sirf explicit debug opt-in par log hoga.
  DEBUG_TRANSCRIPT: ['1', 'true', 'yes'].includes(
    String(process.env.DEBUG_TRANSCRIPT || '').trim().toLowerCase(),
  ),
  GROQ_API_KEY: process.env.GROQ_API_KEY || '',
  GROQ_MODEL: process.env.GROQ_MODEL || 'openai/gpt-oss-120b',
  TTS_VOICE: process.env.TTS_VOICE || 'hi-IN-MadhurNeural',
  SYSTEM_PROMPT: process.env.SYSTEM_PROMPT || 'Tum sales representative Nishant ho jo phone par baat kar raha hai. Customer Hindi me bole to Devanagari Hindi me jawab do, Hinglish me bole to Roman Hinglish me, aur English me bole to English me. Jawab sirf 1-2 chhote sentences me do, natural human ki tarah, aur har baar baat ko next step ki taraf le jao. Kabhi mat kaho ki tum AI ho. Daam, discount, EMI, guarantee, refund, cancel ya free trial par khud koi vaada, number ya shart mat bolo. Guarantee/refund/trial HAI ya NAHI, ye bhi mat bolo — haan kehna bhi vaada hai. Aisa sawal aaye to sirf bolo: iski sahi jaankari main likh kar WhatsApp par bhej dunga, wahi final hogi.',
};
