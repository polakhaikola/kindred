import { useState } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { api, errorMessage } from '@/api';
import { Button } from '@/components/Button';
import { Card } from '@/components/Card';
import { Checkbox } from '@/components/Checkbox';
import { NOTICE_POINTS, POLICY_VERSION } from '@/lib/consent';
import { useSession } from '@/lib/session';
import { colors, font, leading, radius, space } from '@/theme';

// Shown once after the first sign-in (day 13): the pilot is 18+ only, and the core consent
// stores that confirmation with the notice version and the time (CLAUDE.md rule 4).
export default function ConsentScreen() {
  const { refreshMe, signOut } = useSession();
  const [adult, setAdult] = useState(false);
  const [agreed, setAgreed] = useState(false);
  const [saving, setSaving] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  async function accept() {
    if (!api || !adult || !agreed) return;
    setSaving(true);
    setProblem(null);
    try {
      await api.post('/consents', {
        purpose: 'core',
        policy_version: POLICY_VERSION,
        confirmed_18_plus: true,
      });
      await refreshMe(); // consent_required turns false and the tabs open
    } catch (error) {
      setProblem(errorMessage(error));
      setSaving(false);
    }
  }

  return (
    <SafeAreaView style={styles.safe}>
      <ScrollView contentContainerStyle={styles.content}>
        <Text style={styles.title} accessibilityRole="header">
          Before you start
        </Text>
        <Text style={styles.lede}>Here is how Kindred uses your data. It&apos;s short.</Text>

        <Card style={styles.notice}>
          {NOTICE_POINTS.map((point) => (
            <View key={point} style={styles.point}>
              <View style={styles.bullet} />
              <Text style={styles.pointText}>{point}</Text>
            </View>
          ))}
          <Text style={styles.version}>Privacy notice version {POLICY_VERSION}</Text>
        </Card>

        <View style={styles.checks}>
          <Checkbox checked={adult} onChange={setAdult}>
            I am 18 or older.
          </Checkbox>
          <Checkbox checked={agreed} onChange={setAgreed}>
            I have read how Kindred uses my data and I agree.
          </Checkbox>
        </View>

        <Text style={styles.small}>
          The pilot is for students aged 18 and over. If you are younger, please log out; we hope to
          see you later.
        </Text>

        {problem ? (
          <Text style={styles.problem} accessibilityRole="alert">
            {problem}
          </Text>
        ) : null}

        <Button
          label="Continue"
          onPress={() => void accept()}
          disabled={!adult || !agreed}
          loading={saving}
        />
        <Button label="Log out" variant="ghost" onPress={() => void signOut()} disabled={saving} />
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.background },
  content: { padding: space.xl, gap: space.lg, paddingBottom: space.xxl },
  title: { fontSize: font.heading, fontWeight: '800', color: colors.ink, marginTop: space.lg },
  lede: { fontSize: font.body, color: colors.muted, lineHeight: leading.body },
  notice: { gap: space.md },
  point: { flexDirection: 'row', gap: space.md, alignItems: 'flex-start' },
  bullet: {
    width: 8,
    height: 8,
    borderRadius: radius.pill,
    backgroundColor: colors.teal,
    marginTop: 7,
  },
  pointText: { flex: 1, fontSize: font.body, color: colors.inkSoft, lineHeight: leading.body },
  version: { fontSize: font.caption, color: colors.muted },
  checks: { gap: space.sm },
  small: { fontSize: font.small, color: colors.muted, lineHeight: leading.small },
  problem: { fontSize: font.small, color: colors.accentDark, lineHeight: leading.small },
});
