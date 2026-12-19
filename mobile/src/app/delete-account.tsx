import { router } from 'expo-router';
import { useState } from 'react';
import { ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { errorMessage } from '@/api';
import { Button } from '@/components/Button';
import { Card } from '@/components/Card';
import { useSession } from '@/lib/session';
import { colors, font, leading, radius, space } from '@/theme';

const WHAT_GOES = [
  'Your account and university email',
  'Your profile, tags, answers and matches',
  'Your consents, sign-ins on every phone, and your messages',
  'The keys that protect your private data, so encrypted copies become unreadable',
];

// Day 17: a real deletion with a confirmation step. Typing DELETE makes it deliberate.
export default function DeleteAccountScreen() {
  const { deleteAccount } = useSession();
  const [typed, setTyped] = useState('');
  const [deleting, setDeleting] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const confirmed = typed.trim().toUpperCase() === 'DELETE';

  async function confirm() {
    if (!confirmed) return;
    setDeleting(true);
    setProblem(null);
    try {
      await deleteAccount(); // signed out: the login screen opens
    } catch (error) {
      setProblem(`Your account was not deleted. ${errorMessage(error)}`);
      setDeleting(false);
    }
  }

  return (
    <SafeAreaView style={styles.safe}>
      <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
        <Text style={styles.title} accessibilityRole="header">
          Delete your account
        </Text>
        <Text style={styles.lede}>This happens at once and cannot be undone. Deleted:</Text>
        <Card style={styles.card}>
          {WHAT_GOES.map((item) => (
            <View key={item} style={styles.point}>
              <View style={styles.bullet} />
              <Text style={styles.pointText}>{item}</Text>
            </View>
          ))}
        </Card>
        <Text style={styles.muted}>
          A note that an account was deleted is kept, with nothing about you in it.
        </Text>
        <Text style={styles.label}>Type DELETE to confirm</Text>
        <TextInput
          accessibilityLabel="Type DELETE to confirm"
          style={styles.input}
          value={typed}
          onChangeText={setTyped}
          autoCapitalize="characters"
          autoCorrect={false}
          placeholder="DELETE"
          placeholderTextColor={colors.muted}
        />
        {problem ? <Text style={styles.problem}>{problem}</Text> : null}
        <Button
          label="Delete my account"
          onPress={() => void confirm()}
          loading={deleting}
          disabled={!confirmed}
        />
        <Button label="Keep my account" variant="ghost" onPress={() => router.back()} />
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.background },
  content: { padding: space.xl, gap: space.lg },
  title: { fontSize: font.heading, fontWeight: '800', color: colors.ink },
  lede: { fontSize: font.body, color: colors.inkSoft, lineHeight: leading.body },
  card: { gap: space.md },
  point: { flexDirection: 'row', gap: space.md },
  bullet: { width: 6, height: 6, borderRadius: 3, backgroundColor: colors.accent, marginTop: 9 },
  pointText: { flex: 1, fontSize: font.body, color: colors.ink, lineHeight: leading.body },
  muted: { fontSize: font.small, color: colors.muted, lineHeight: leading.small },
  label: { fontSize: font.small, fontWeight: '700', color: colors.inkSoft },
  input: {
    minHeight: 48,
    borderWidth: 1.5,
    borderColor: colors.line,
    borderRadius: radius.md,
    paddingHorizontal: space.lg,
    fontSize: font.body,
    color: colors.ink,
    backgroundColor: colors.surface,
  },
  problem: { fontSize: font.small, color: colors.accentDark, lineHeight: leading.small },
});
