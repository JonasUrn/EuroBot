import { NextResponse } from 'next/server';
import { getSupabase } from '@/lib/supabase';
import type { WaitlistEntry, ApiResponse } from '@/types';

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export async function POST(request: Request) {
  try {
    const body = (await request.json()) as WaitlistEntry;

    if (!body.email || !EMAIL_REGEX.test(body.email)) {
      return NextResponse.json<ApiResponse>(
        { success: false, message: 'Please enter a valid email address.' },
        { status: 400 }
      );
    }

    if (!body.marketingConsent) {
      return NextResponse.json<ApiResponse>(
        {
          success: false,
          message: 'Please agree to receive marketing emails.',
        },
        { status: 400 }
      );
    }

    const email = body.email.trim().toLowerCase();

    const { error } = await getSupabase()
      .from('waitlist')
      .insert({ email, marketing_consent: body.marketingConsent });

    if (error) {
      if (error.code === '23505') {
        return NextResponse.json<ApiResponse>(
          {
            success: false,
            message: 'This email is already on the waitlist.',
          },
          { status: 409 }
        );
      }
      throw error;
    }

    return NextResponse.json<ApiResponse>(
      {
        success: true,
        message: "You're on the list! We'll be in touch.",
      },
      { status: 201 }
    );
  } catch (err) {
    console.error('Waitlist API error:', err);
    const message =
      err instanceof Error ? err.message : 'Something went wrong.';
    return NextResponse.json<ApiResponse>(
      { success: false, message },
      { status: 500 }
    );
  }
}
