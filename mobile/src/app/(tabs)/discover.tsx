import { useMemo, useState } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { Avatar } from '@/components/Avatar';
import { Button } from '@/components/Button';
import { Card } from '@/components/Card';
import { Chip } from '@/components/Chip';
import { lookingLabel, people, type Person } from '@/data/mock';
import { useSession } from '@/lib/session';
import { colors, font, leading, radius, space } from '@/theme';

type Mode = 'all' | 'friends' | 'study';

const MODES: { key: Mode; label: string }[] = [
  { key: 'all', label: 'Everyone' },
  { key: 'friends', label: 'Friends' },
  { key: 'study', label: 'Study partners' },
];

function fitsMode(p: Person, mode: Mode): boolean {
  if (mode === 'all') return true;
  return p.lookingFor === mode || p.lookingFor === 'both';
}

export default function DiscoverScreen() {
  const { saidHi, sayHi } = useSession();
  const [mode, setMode] = useState<Mode>('all');
  // "Maybe later" only hides someone for now. Nobody is ever told you passed.
  const [later, setLater] = useState<string[]>([]);
  const [justSaidHi, setJustSaidHi] = useState<string | null>(null);

  const deck = useMemo(
    () =>
      people.filter((p) => fitsMode(p, mode) && !saidHi.includes(p.id) && !later.includes(p.id)),
    [mode, saidHi, later],
  );
  const card = deck[0];
  const total = people.filter((p) => fitsMode(p, mode)).length;

  return (
    <SafeAreaView style={styles.safe} edges={['top']}>
      <ScrollView contentContainerStyle={styles.content}>
        <View style={styles.headerRow}>
          <Text style={styles.title} accessibilityRole="header">
            Discover
          </Text>
          {card ? (
            <Text style={styles.count}>
              {total - deck.length + 1} of {total} today
            </Text>
          ) : null}
        </View>

        <View style={styles.chipRow}>
          {MODES.map((m) => (
            <Chip
              key={m.key}
              label={m.label}
              selected={mode === m.key}
              onPress={() => setMode(m.key)}
            />
          ))}
        </View>

        {justSaidHi ? (
          <Text style={styles.toast} accessibilityLiveRegion="polite">
            You said hi to {justSaidHi}. If they say hi back, you can chat and see each other&apos;s
            photos.
          </Text>
        ) : null}

        {card ? (
          <Card style={styles.card}>
            <View style={styles.why}>
              <View style={styles.whyHead}>
                <Text style={styles.whyKicker}>Why you match</Text>
                <Text style={styles.whyScore}>{card.matchPercent}% in sync</Text>
              </View>
              <Text style={styles.whyText}>{card.why}</Text>
            </View>

            <View style={styles.rows}>
              {card.shared.map((s) => (
                <View key={s.kind} style={styles.row}>
                  <Text style={styles.rowKind}>{s.kind}</Text>
                  <Text style={styles.rowValue}>{s.value}</Text>
                </View>
              ))}
            </View>

            <Text style={styles.saturday}>
              <Text style={styles.bold}>Free Saturday: </Text>
              {card.saturday}
            </Text>

            <View style={styles.person}>
              <Avatar initials={card.initials} tint={card.tint} size={56} hidden />
              <View style={styles.flex}>
                <Text style={styles.name}>{card.name}</Text>
                <Text style={styles.dept}>
                  {card.dept} · Looking for {lookingLabel(card.lookingFor)}
                </Text>
              </View>
            </View>

            <View style={styles.actions}>
              <Button
                label="Maybe later"
                variant="secondary"
                flex
                onPress={() => {
                  setJustSaidHi(null);
                  setLater((l) => [...l, card.id]);
                }}
              />
              <Button
                label="Say hi"
                flex
                onPress={() => {
                  setJustSaidHi(card.name);
                  sayHi(card.id);
                }}
              />
            </View>
          </Card>
        ) : (
          <Card style={[styles.card, styles.empty]}>
            <Text style={styles.emptyTitle}>You&apos;re all caught up</Text>
            <Text style={styles.emptyText}>
              New people tomorrow at 9 AM. Meanwhile, groups are a low-pressure way to meet people.
            </Text>
            {later.length > 0 ? (
              <Button
                label="Revisit maybe-laters"
                variant="secondary"
                onPress={() => {
                  setJustSaidHi(null);
                  setLater([]);
                }}
              />
            ) : null}
          </Card>
        )}

        <Text style={styles.footnote}>Photos stay hidden until you both say hi.</Text>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.background },
  content: { padding: space.xl, gap: space.lg, paddingBottom: space.xxl },
  flex: { flex: 1 },
  headerRow: { flexDirection: 'row', alignItems: 'baseline', justifyContent: 'space-between' },
  title: { fontSize: font.heading, fontWeight: '800', color: colors.ink },
  count: { fontSize: font.small, color: colors.muted, fontWeight: '600' },
  chipRow: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
  toast: {
    fontSize: font.small,
    color: colors.tealDark,
    backgroundColor: colors.tealSoft,
    padding: space.md,
    borderRadius: radius.md,
    overflow: 'hidden',
    lineHeight: leading.small,
  },
  card: { gap: space.lg, padding: space.xl },
  why: {
    backgroundColor: colors.tealSoft,
    borderRadius: radius.md,
    padding: space.lg,
    gap: space.sm,
  },
  whyHead: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'baseline' },
  whyKicker: {
    fontSize: font.caption,
    fontWeight: '800',
    color: colors.tealDark,
    textTransform: 'uppercase',
    letterSpacing: 0.6,
  },
  whyScore: { fontSize: font.small, fontWeight: '700', color: colors.tealDark },
  whyText: {
    fontSize: font.title,
    fontWeight: '600',
    color: colors.ink,
    lineHeight: leading.title,
  },
  rows: { gap: space.sm },
  row: { flexDirection: 'row', gap: space.md },
  rowKind: { width: 72, fontSize: font.small, color: colors.muted, fontWeight: '600' },
  rowValue: { flex: 1, fontSize: font.small, color: colors.ink },
  saturday: { fontSize: font.small, color: colors.inkSoft, lineHeight: leading.small },
  bold: { fontWeight: '700', color: colors.ink },
  person: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.md,
    paddingTop: space.lg,
    borderTopWidth: 1,
    borderTopColor: colors.line,
  },
  name: { fontSize: font.title, fontWeight: '700', color: colors.ink },
  dept: { fontSize: font.small, color: colors.muted, marginTop: 2 },
  actions: { flexDirection: 'row', gap: space.md },
  empty: { alignItems: 'center' },
  emptyTitle: { fontSize: font.title, fontWeight: '700', color: colors.ink },
  emptyText: {
    fontSize: font.body,
    color: colors.muted,
    textAlign: 'center',
    lineHeight: leading.body,
  },
  footnote: { fontSize: font.small, color: colors.muted, textAlign: 'center' },
});
