import { useEffect, useRef, useState, type ComponentRef } from 'react';
import {
  KeyboardAvoidingView,
  Platform,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { Button } from '@/components/Button';
import { configResult } from '@/config';
import { formatSeconds, secondsLeft } from '@/lib/countdown';
import { loginProblem, type LoginProblem } from '@/lib/login-errors';
import { useSession } from '@/lib/session';
import { isSixDigitCode, isUniversityEmail, normaliseEmail } from '@/lib/validation';
import { colors, font, leading, radius, space } from '@/theme';

// Sign-in with a university email and a 6-digit code (day 12). The backend decides who may
// sign in; the checks here only help the student type the right thing.

/** Seconds until "Send a new code" works, ticking once a second. */
function useCountdown(untilMs: number | null): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (untilMs === null) return;
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, [untilMs]);
  return untilMs === null ? 0 : secondsLeft(untilMs, now);
}

function Problem({ problem, onRetry }: { problem: LoginProblem; onRetry?: () => void }) {
  return (
    <View
      style={[styles.problem, problem.offline && styles.offline]}
      accessibilityRole="alert"
      accessibilityLiveRegion="assertive"
    >
      <Text style={styles.problemText}>{problem.message}</Text>
      {problem.offline && onRetry ? (
        <Button label="Try again" variant="secondary" onPress={onRetry} />
      ) : null}
    </View>
  );
}

export default function LoginScreen() {
  const { requestCode, verify } = useSession();
  const [step, setStep] = useState<'email' | 'code'>('email');
  const [email, setEmail] = useState('');
  const [code, setCode] = useState('');
  const [touched, setTouched] = useState(false);
  const [busy, setBusy] = useState<'sending' | 'verifying' | null>(null);
  const [problem, setProblem] = useState<LoginProblem | null>(null);
  const [resendAt, setResendAt] = useState<number | null>(null);
  const [expiresInMinutes, setExpiresInMinutes] = useState(10);
  const codeInput = useRef<ComponentRef<typeof TextInput>>(null);
  const resendIn = useCountdown(resendAt);

  const emailOk = isUniversityEmail(email);
  const showEmailError = touched && email.length > 0 && !emailOk;
  const address = normaliseEmail(email);

  async function sendCode() {
    setTouched(true);
    if (!emailOk || busy) return;
    setBusy('sending');
    setProblem(null);
    try {
      const sent = await requestCode(address);
      setResendAt(Date.now() + sent.resend_after_seconds * 1000);
      setExpiresInMinutes(Math.round(sent.expires_in_seconds / 60));
      setCode('');
      setStep('code');
      setTimeout(() => codeInput.current?.focus(), 100);
    } catch (error) {
      setProblem(loginProblem(error, 'email'));
    } finally {
      setBusy(null);
    }
  }

  async function submitCode(value: string) {
    if (!isSixDigitCode(value) || busy) return;
    setBusy('verifying');
    setProblem(null);
    try {
      await verify(address, value);
      // The root layout swaps to the next screen; nothing more to do here.
    } catch (error) {
      setProblem(loginProblem(error, 'code'));
      setCode('');
      setBusy(null);
    }
  }

  function onCodeChange(text: string) {
    const digits = text.replace(/\D/g, '').slice(0, 6);
    setCode(digits);
    if (digits.length === 6) void submitCode(digits); // pasted or autofilled codes
  }

  return (
    <SafeAreaView style={styles.safe}>
      <KeyboardAvoidingView
        style={styles.flex}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      >
        <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
          <View style={styles.logo}>
            <Text style={styles.logoText}>K</Text>
          </View>
          <Text style={styles.brand} accessibilityRole="header">
            Kindred
          </Text>
          <Text style={styles.tagline}>
            Find your people on campus. Friends and study partners who get you, not your GPA.
          </Text>

          {!configResult.ok ? (
            <Problem
              problem={{
                message: `This build can't reach Kindred: ${configResult.error}`,
                offline: false,
              }}
            />
          ) : step === 'email' ? (
            <View style={styles.form}>
              <Text style={styles.label} nativeID="emailLabel">
                University email
              </Text>
              <TextInput
                accessibilityLabelledBy="emailLabel"
                style={[styles.input, showEmailError && styles.inputError]}
                value={email}
                onChangeText={(t) => {
                  setEmail(t);
                  setProblem(null);
                }}
                onBlur={() => setTouched(true)}
                onSubmitEditing={() => void sendCode()}
                placeholder="you@student.aiub.edu"
                placeholderTextColor={colors.muted}
                keyboardType="email-address"
                autoCapitalize="none"
                autoCorrect={false}
                autoComplete="email"
                textContentType="emailAddress"
                returnKeyType="send"
                editable={busy === null}
              />
              <Text style={[styles.help, showEmailError && styles.helpError]}>
                {showEmailError
                  ? 'Use your university email, the one ending in @student.aiub.edu.'
                  : "Your university email, for example you@student.aiub.edu. We only use it to confirm you're a student; it never shows on your profile."}
              </Text>
              {problem ? <Problem problem={problem} onRetry={() => void sendCode()} /> : null}
              <Button
                label="Send verification code"
                onPress={() => void sendCode()}
                disabled={!email}
                loading={busy === 'sending'}
              />
            </View>
          ) : (
            <View style={styles.form}>
              <Text style={styles.title}>Check your inbox</Text>
              <Text style={styles.help}>
                We sent a 6-digit code to {address}. It works once and expires in {expiresInMinutes}{' '}
                minutes. Not there? Check your junk folder.
              </Text>
              <TextInput
                ref={codeInput}
                accessibilityLabel="6-digit code"
                style={[styles.input, styles.codeInput, problem && styles.inputError]}
                value={code}
                onChangeText={onCodeChange}
                placeholder="••••••"
                placeholderTextColor={colors.muted}
                keyboardType="number-pad"
                autoComplete="one-time-code"
                textContentType="oneTimeCode"
                maxLength={6}
                editable={busy === null}
              />
              {problem ? <Problem problem={problem} onRetry={() => void submitCode(code)} /> : null}
              <Button
                label="Verify and continue"
                onPress={() => void submitCode(code)}
                disabled={!isSixDigitCode(code)}
                loading={busy === 'verifying'}
              />
              <Button
                label={
                  resendIn > 0 ? `Send a new code in ${formatSeconds(resendIn)}` : 'Send a new code'
                }
                variant="secondary"
                onPress={() => void sendCode()}
                disabled={resendIn > 0 || busy !== null}
                loading={busy === 'sending'}
              />
              <Button
                label="Use a different email"
                variant="ghost"
                disabled={busy !== null}
                onPress={() => {
                  setCode('');
                  setProblem(null);
                  setStep('email');
                }}
              />
            </View>
          )}

          <Text style={styles.footer}>
            Only verified students from your university can see you. Dating is off unless you turn
            it on.
          </Text>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.background },
  flex: { flex: 1 },
  content: { flexGrow: 1, justifyContent: 'center', padding: space.xl, gap: space.md },
  logo: {
    width: 56,
    height: 56,
    borderRadius: radius.md,
    backgroundColor: colors.accent,
    alignItems: 'center',
    justifyContent: 'center',
  },
  logoText: { color: colors.surface, fontSize: 28, fontWeight: '800' },
  brand: { fontSize: font.hero, fontWeight: '800', color: colors.ink, marginTop: space.sm },
  tagline: { fontSize: font.body, color: colors.muted, lineHeight: leading.body },
  form: { gap: space.md, marginTop: space.xl },
  title: { fontSize: font.heading, fontWeight: '800', color: colors.ink },
  label: { fontSize: font.small, fontWeight: '700', color: colors.ink },
  input: {
    minHeight: 52,
    borderWidth: 1.5,
    borderColor: colors.line,
    borderRadius: radius.md,
    backgroundColor: colors.surface,
    paddingHorizontal: space.lg,
    fontSize: font.body,
    color: colors.ink,
  },
  inputError: { borderColor: colors.accent },
  codeInput: { fontSize: 26, letterSpacing: 10, textAlign: 'center', fontWeight: '700' },
  help: { fontSize: font.small, color: colors.muted, lineHeight: leading.small },
  helpError: { color: colors.accentDark },
  problem: {
    gap: space.sm,
    padding: space.md,
    borderRadius: radius.md,
    backgroundColor: colors.accentSoft,
    borderWidth: 1,
    borderColor: colors.accentLine,
  },
  offline: { backgroundColor: colors.chip, borderColor: colors.line },
  problemText: { fontSize: font.small, color: colors.ink, lineHeight: leading.small },
  footer: {
    fontSize: font.small,
    color: colors.muted,
    textAlign: 'center',
    marginTop: space.xl,
    lineHeight: leading.small,
  },
});
