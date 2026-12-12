import { useRef, useState, type ComponentRef } from 'react';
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
import { useSession } from '@/lib/session';
import { isSixDigitCode, isUniversityEmail, normaliseEmail } from '@/lib/validation';
import { colors, font, radius, space } from '@/theme';

// Mock sign-in: no email is sent and any 6-digit code works.
// The real one-time code flow arrives with the backend auth endpoints.
export default function LoginScreen() {
  const { signIn } = useSession();
  const [step, setStep] = useState<'email' | 'code'>('email');
  const [email, setEmail] = useState('');
  const [code, setCode] = useState('');
  const [touched, setTouched] = useState(false);
  const codeInput = useRef<ComponentRef<typeof TextInput>>(null);

  const emailOk = isUniversityEmail(email);
  const showEmailError = touched && email.length > 0 && !emailOk;

  function sendCode() {
    setTouched(true);
    if (!emailOk) return;
    setStep('code');
    setTimeout(() => codeInput.current?.focus(), 100);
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

          {step === 'email' ? (
            <View style={styles.form}>
              <Text style={styles.label} nativeID="emailLabel">
                University email
              </Text>
              <TextInput
                accessibilityLabelledBy="emailLabel"
                style={[styles.input, showEmailError && styles.inputError]}
                value={email}
                onChangeText={setEmail}
                onBlur={() => setTouched(true)}
                onSubmitEditing={sendCode}
                placeholder="you@university.ac.bd"
                placeholderTextColor={colors.muted}
                keyboardType="email-address"
                autoCapitalize="none"
                autoCorrect={false}
                autoComplete="email"
                textContentType="emailAddress"
                returnKeyType="send"
              />
              <Text style={[styles.help, showEmailError && styles.helpError]}>
                {showEmailError
                  ? 'Use your university email, for example one ending in .ac.bd or .edu.'
                  : "We only use it to confirm you're a student. It never shows on your profile."}
              </Text>
              <Button label="Send verification code" onPress={sendCode} disabled={!email} />
            </View>
          ) : (
            <View style={styles.form}>
              <Text style={styles.title}>Check your inbox</Text>
              <Text style={styles.help}>We sent a 6-digit code to {normaliseEmail(email)}</Text>
              <TextInput
                ref={codeInput}
                accessibilityLabel="6-digit code"
                style={[styles.input, styles.codeInput]}
                value={code}
                onChangeText={(t) => setCode(t.replace(/\D/g, '').slice(0, 6))}
                placeholder="••••••"
                placeholderTextColor={colors.muted}
                keyboardType="number-pad"
                autoComplete="one-time-code"
                textContentType="oneTimeCode"
                maxLength={6}
              />
              <Text style={styles.demo}>Demo: no email is sent yet. Any 6 digits work.</Text>
              <Button
                label="Verify and continue"
                onPress={() => signIn(normaliseEmail(email))}
                disabled={!isSixDigitCode(code)}
              />
              <Button
                label="Use a different email"
                variant="ghost"
                onPress={() => {
                  setCode('');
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
  tagline: { fontSize: font.body, color: colors.muted, lineHeight: 22 },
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
  help: { fontSize: font.small, color: colors.muted, lineHeight: 19 },
  helpError: { color: colors.accentDark },
  demo: { fontSize: font.small, color: colors.tealDark },
  footer: {
    fontSize: font.small,
    color: colors.muted,
    textAlign: 'center',
    marginTop: space.xl,
    lineHeight: 19,
  },
});
