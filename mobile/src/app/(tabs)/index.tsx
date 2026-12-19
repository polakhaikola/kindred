import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { Avatar } from '@/components/Avatar';
import { Button } from '@/components/Button';
import { Card } from '@/components/Card';
import { Chip } from '@/components/Chip';
import { MatchStates, NoMatches } from '@/components/MatchStates';
import { SectionHeader } from '@/components/SectionHeader';
import { groups, moods, questionOfTheDay } from '@/data/mock';
import { initials, sharedRows, studyLine, tint } from '@/lib/match-card';
import { useStudentData } from '@/lib/student-data';
import { colors, font, leading, radius, space } from '@/theme';

function greeting(now: Date): string {
  const h = now.getHours();
  if (h < 12) return 'Good morning';
  if (h < 17) return 'Good afternoon';
  return 'Good evening';
}

export default function TodayScreen() {
  const now = new Date();
  const dateLabel = now.toLocaleDateString('en-GB', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
  });
  const { profile, loadProfile, matches, loadMatches } = useStudentData();
  useEffect(() => {
    void loadProfile();
    void loadMatches('friends');
  }, [loadProfile, loadMatches]);
  const friends = matches.friends;
  const todaysMatches =
    friends.state === 'ready'
      ? friends.result.matches.filter((m) => !m.is_exploration).slice(0, 3)
      : [];
  const firstName =
    profile.state === 'ready' && profile.profile
      ? profile.profile.display_name.split(/\s+/)[0]
      : null;

  const [answer, setAnswer] = useState('');
  const [shared, setShared] = useState(false);
  const [mood, setMood] = useState<string | null>(null);
  const moodReply = moods.find((m) => m.label === mood)?.reply;

  return (
    <SafeAreaView style={styles.safe} edges={['top']}>
      <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
        <Text style={styles.date}>{dateLabel}</Text>
        <Text style={styles.hello} accessibilityRole="header">
          {greeting(now)}
          {firstName ? `, ${firstName}` : ''}
        </Text>

        <View>
          <SectionHeader title="Today's matches" note="New ones every day" />
          <MatchStates matches={friends} onRetry={() => void loadMatches('friends', true)} />
          {friends.state === 'ready' && todaysMatches.length === 0 ? (
            <NoMatches modeOff={!friends.result.mode_enabled} />
          ) : null}
          <ScrollView
            horizontal
            showsHorizontalScrollIndicator={false}
            contentContainerStyle={styles.matchRow}
          >
            {todaysMatches.map((m) => (
              <Pressable
                key={m.id}
                accessibilityRole="button"
                accessibilityLabel={`${m.display_name}, ${m.score}% in sync. See why you match.`}
                onPress={() => router.navigate('/discover')}
                style={({ pressed }) => [styles.matchCard, pressed && { opacity: 0.85 }]}
              >
                <View style={styles.matchTop}>
                  <Avatar initials={initials(m.display_name)} tint={tint(m.id)} size={44} hidden />
                  <View style={styles.flex}>
                    <Text style={styles.matchName}>{m.display_name}</Text>
                    <Text style={styles.matchDept}>{studyLine(m.department, m.year_of_study)}</Text>
                  </View>
                  <Text style={styles.matchScore}>{m.score}%</Text>
                </View>
                <Text style={styles.matchWhy} numberOfLines={3}>
                  {m.reasons[0] ?? ''}
                </Text>
                <View style={styles.tagRow}>
                  {sharedRows(m)
                    .slice(0, 2)
                    .map((row) => (
                      <Text key={row.kind} style={styles.tag} numberOfLines={1}>
                        {row.value}
                      </Text>
                    ))}
                </View>
                <Text style={styles.link}>See why you match</Text>
              </Pressable>
            ))}
          </ScrollView>
        </View>

        <View>
          <SectionHeader title="Groups for you" />
          <View style={styles.stack}>
            {groups.map((g) => (
              <Card key={g.id} style={styles.groupCard}>
                <View style={[styles.badge, { backgroundColor: g.tint }]}>
                  <Text style={[styles.badgeText, { color: g.ink }]}>{g.badge}</Text>
                </View>
                <View style={styles.flex}>
                  <Text style={styles.groupName}>{g.name}</Text>
                  <Text style={styles.groupMeta}>
                    {g.when} · {g.where}
                  </Text>
                </View>
                <Text style={styles.spots}>{g.spotsLeft} left</Text>
              </Card>
            ))}
          </View>
        </View>

        <Card style={styles.stack}>
          <Text style={styles.cardKicker}>Question of the day</Text>
          <Text style={styles.cardTitle}>{questionOfTheDay}</Text>
          {shared ? (
            <>
              <Text style={styles.quote}>“{answer}”</Text>
              <Text style={styles.muted}>Shared with your matches.</Text>
            </>
          ) : (
            <>
              <TextInput
                accessibilityLabel="Your answer"
                style={styles.input}
                value={answer}
                onChangeText={setAnswer}
                placeholder="Type a short answer"
                placeholderTextColor={colors.muted}
                maxLength={140}
              />
              <Button label="Share" onPress={() => setShared(true)} disabled={!answer.trim()} />
            </>
          )}
        </Card>

        <Card style={styles.stack}>
          <Text style={styles.cardTitle}>How&apos;s your week feeling?</Text>
          <Text style={styles.muted}>Just for you. Nobody else sees this.</Text>
          <View style={styles.chipRow}>
            {moods.map((m) => (
              <Chip
                key={m.label}
                label={m.label}
                selected={mood === m.label}
                onPress={() => setMood(m.label)}
              />
            ))}
          </View>
          {moodReply ? <Text style={styles.kin}>{moodReply}</Text> : null}
        </Card>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.background },
  content: { padding: space.xl, gap: space.xl, paddingBottom: space.xxl },
  flex: { flex: 1 },
  date: { fontSize: font.small, color: colors.muted, fontWeight: '600' },
  hello: { fontSize: font.heading, fontWeight: '800', color: colors.ink, marginTop: -space.lg },
  matchRow: { gap: space.md, paddingRight: space.xl },
  matchCard: {
    width: 240,
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.line,
    padding: space.lg,
    gap: space.md,
  },
  matchTop: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  matchName: {
    fontSize: font.body,
    fontWeight: '700',
    color: colors.ink,
    lineHeight: leading.body,
  },
  matchScore: { fontSize: font.small, fontWeight: '700', color: colors.tealDark },
  matchDept: { fontSize: font.small, color: colors.muted },
  matchWhy: { fontSize: font.small, color: colors.inkSoft, lineHeight: leading.small },
  tagRow: { flexDirection: 'row', gap: space.xs, flexWrap: 'wrap' },
  tag: {
    fontSize: font.caption,
    color: colors.tealDark,
    backgroundColor: colors.tealSoft,
    paddingHorizontal: space.sm,
    paddingVertical: 3,
    borderRadius: radius.pill,
    overflow: 'hidden',
    maxWidth: 200,
  },
  link: { fontSize: font.small, fontWeight: '700', color: colors.accent },
  stack: { gap: space.md },
  groupCard: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  badge: {
    width: 48,
    height: 48,
    borderRadius: radius.md,
    alignItems: 'center',
    justifyContent: 'center',
  },
  badgeText: { fontSize: font.caption, fontWeight: '800' },
  groupName: { fontSize: font.body, fontWeight: '700', color: colors.ink },
  groupMeta: { fontSize: font.small, color: colors.muted, marginTop: 2 },
  spots: { fontSize: font.caption, fontWeight: '700', color: colors.accentDark },
  cardKicker: {
    fontSize: font.caption,
    fontWeight: '800',
    color: colors.teal,
    textTransform: 'uppercase',
    letterSpacing: 0.6,
  },
  cardTitle: {
    fontSize: font.title,
    fontWeight: '700',
    color: colors.ink,
    lineHeight: leading.title,
  },
  input: {
    minHeight: 48,
    borderWidth: 1.5,
    borderColor: colors.line,
    borderRadius: radius.md,
    paddingHorizontal: space.lg,
    fontSize: font.body,
    color: colors.ink,
  },
  quote: { fontSize: font.body, fontStyle: 'italic', color: colors.inkSoft },
  muted: { fontSize: font.small, color: colors.muted },
  chipRow: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
  kin: {
    fontSize: font.small,
    color: colors.tealDark,
    backgroundColor: colors.tealSoft,
    padding: space.md,
    borderRadius: radius.md,
    lineHeight: leading.small,
    overflow: 'hidden',
  },
});
