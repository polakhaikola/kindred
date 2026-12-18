import { StyleSheet, Text } from 'react-native';

import { Button } from '@/components/Button';
import { ComingSoon } from '@/components/ComingSoon';
import { ServerStatus } from '@/components/ServerStatus';
import { useSession } from '@/lib/session';
import { colors, font } from '@/theme';

export default function ProfileScreen() {
  const { email, signOut } = useSession();

  return (
    <ComingSoon
      title="Profile"
      icon="person-circle-outline"
      text="Your tags, courses and mode toggles (friends, study, opt-in dating) are coming soon."
    >
      <Text style={styles.email}>Signed in as {email}</Text>
      <Button label="Log out" variant="secondary" onPress={signOut} />
      <ServerStatus />
    </ComingSoon>
  );
}

const styles = StyleSheet.create({
  email: { fontSize: font.small, color: colors.muted },
});
