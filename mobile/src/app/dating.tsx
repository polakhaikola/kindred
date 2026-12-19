import { router } from 'expo-router';
import { useState } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { api, errorMessage } from '@/api';
import { Button } from '@/components/Button';
import { Card } from '@/components/Card';
import { Checkbox } from '@/components/Checkbox';
import { DATING_POINTS, POLICY_VERSION } from '@/lib/consent';
import { colors, font, leading, space } from '@/theme';

// Day 16: dating is a deliberate choice on its own screen, never a default or a single tap
// (tracker; CLAUDE.md). Turning it on records the dating consent on the server.
export default function DatingOptInScreen() {
  const [understood, setUnderstood] = useState(false);
  const [saving, setSaving] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  async function optIn() {
    if (!api || !understood) return;
    setSaving(true);
    setProblem(null);
    try {
      await api.post('/modes/dating/opt-in', {
        policy_version: POLICY_VERSION,
        i_understand: true,
      });
      router.back();
    } catch (error) {
      setProblem(errorMessage(error));
      setSaving(false);
    }
  }

  return (
    <SafeAreaView style={styles.safe}>
      <ScrollView contentContainerStyle={styles.content}>
        <Text style={styles.title} accessibilityRole="header">
          Dating mode
        </Text>
        <Text style={styles.lede}>
          Kindred is for friends and study partners first. Dating is extra, and only if you want it.
        </Text>
        <Card style={styles.card}>
          {DATING_POINTS.map((point) => (
            <View key={point} style={styles.point}>
              <View style={styles.bullet} />
              <Text style={styles.pointText}>{point}</Text>
            </View>
          ))}
        </Card>
        <Checkbox checked={understood} onChange={setUnderstood}>
          I understand dating is separate and optional, and I want to turn it on.
        </Checkbox>
        {problem ? <Text style={styles.problem}>{problem}</Text> : null}
        <Button
          label="Turn on dating"
          onPress={() => void optIn()}
          loading={saving}
          disabled={!understood}
        />
        <Button label="Not now" variant="ghost" onPress={() => router.back()} />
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
  bullet: { width: 6, height: 6, borderRadius: 3, backgroundColor: colors.teal, marginTop: 9 },
  pointText: { flex: 1, fontSize: font.body, color: colors.ink, lineHeight: leading.body },
  problem: { fontSize: font.small, color: colors.accentDark, lineHeight: leading.small },
});
