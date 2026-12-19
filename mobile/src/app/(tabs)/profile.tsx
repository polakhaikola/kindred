import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { ActivityIndicator, ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { Avatar } from '@/components/Avatar';
import { Button } from '@/components/Button';
import { Card } from '@/components/Card';
import { ModeToggles } from '@/components/profile/ModeToggles';
import { ProfileForm } from '@/components/profile/ProfileForm';
import { TagPicker } from '@/components/profile/TagPicker';
import { ServerStatus } from '@/components/ServerStatus';
import { crashReportingOn, sendTestError } from '@/lib/crash-reporting';
import { initials, studyLine, tint } from '@/lib/match-card';
import { useSession } from '@/lib/session';
import { useStudentData } from '@/lib/student-data';
import { colors, font, leading, space } from '@/theme';

// Day 16: your profile, tags and modes. Everything is saved on the server, so it is the
// same after reinstalling the app or signing in on another phone.
export default function ProfileScreen() {
  const { me, signOut } = useSession();
  const { profile, loadProfile, profileSaved, matchesStale } = useStudentData();
  const [signingOut, setSigningOut] = useState(false);
  const [testSent, setTestSent] = useState(false);

  useEffect(() => {
    void loadProfile();
  }, [loadProfile]);

  const mine = profile.state === 'ready' ? profile.profile : null;

  return (
    <SafeAreaView style={styles.safe} edges={['top']}>
      <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
        <Text style={styles.title} accessibilityRole="header">
          Profile
        </Text>

        {profile.state === 'idle' || profile.state === 'loading' ? (
          <ActivityIndicator color={colors.accent} />
        ) : profile.state === 'error' ? (
          <Card style={styles.section}>
            <Text style={styles.muted}>{profile.message}</Text>
            <Button label="Try again" variant="secondary" onPress={() => void loadProfile(true)} />
          </Card>
        ) : (
          <>
            {mine ? (
              <View style={styles.header}>
                <Avatar
                  initials={initials(mine.display_name)}
                  tint={tint(me?.id ?? 'me')}
                  size={64}
                />
                <View style={styles.flex}>
                  <Text style={styles.name}>{mine.display_name}</Text>
                  <Text style={styles.muted}>
                    {studyLine(mine.department, mine.year_of_study) || 'Add your department'}
                  </Text>
                </View>
              </View>
            ) : (
              <Text style={styles.lede}>
                Set up your profile so Kindred can find people you&apos;ll click with.
              </Text>
            )}

            <Card style={styles.section}>
              <Text style={styles.heading}>{mine ? 'About you' : 'Start here'}</Text>
              <ProfileForm profile={mine} onSaved={profileSaved} />
            </Card>

            {mine ? (
              <>
                <Card style={styles.section}>
                  <Text style={styles.heading}>Your tags</Text>
                  <Text style={styles.muted}>
                    Tap to add or remove. Your matches update after a change.
                  </Text>
                  <TagPicker profile={mine} onChanged={matchesStale} />
                </Card>

                <Card style={styles.section}>
                  <Text style={styles.heading}>Who you want to meet</Text>
                  <ModeToggles onChanged={matchesStale} />
                </Card>
              </>
            ) : null}
          </>
        )}

        <Card style={styles.section}>
          <Text style={styles.heading}>Account</Text>
          {me ? (
            <Text style={styles.muted}>
              Signed in as {me.email}
              {'\n'}
              {me.university.name}
            </Text>
          ) : null}
          <Button
            label="Log out"
            variant="secondary"
            loading={signingOut}
            onPress={() => {
              setSigningOut(true);
              void signOut();
            }}
          />
          <Button
            label="Delete account"
            variant="ghost"
            onPress={() => router.push('/delete-account')}
          />
        </Card>

        <ServerStatus />

        {crashReportingOn() ? (
          <Button
            label={testSent ? 'Test error report sent' : 'Send a test error report'}
            variant="ghost"
            disabled={testSent}
            onPress={() => {
              sendTestError();
              setTestSent(true);
            }}
          />
        ) : null}
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.background },
  content: { padding: space.xl, gap: space.lg, paddingBottom: space.xxl },
  flex: { flex: 1 },
  title: { fontSize: font.heading, fontWeight: '800', color: colors.ink },
  header: { flexDirection: 'row', alignItems: 'center', gap: space.lg },
  name: { fontSize: font.title, fontWeight: '800', color: colors.ink, lineHeight: leading.title },
  lede: { fontSize: font.body, color: colors.inkSoft, lineHeight: leading.body },
  section: { gap: space.md },
  heading: {
    fontSize: font.title,
    fontWeight: '700',
    color: colors.ink,
    lineHeight: leading.title,
  },
  muted: { fontSize: font.small, color: colors.muted, lineHeight: leading.small },
});
