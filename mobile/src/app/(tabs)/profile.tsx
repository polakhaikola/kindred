import { useState } from 'react';
import { StyleSheet, Text } from 'react-native';

import { Button } from '@/components/Button';
import { ComingSoon } from '@/components/ComingSoon';
import { ServerStatus } from '@/components/ServerStatus';
import { useSession } from '@/lib/session';
import { colors, font, leading } from '@/theme';

export default function ProfileScreen() {
  const { me, signOut } = useSession();
  const [signingOut, setSigningOut] = useState(false);

  return (
    <ComingSoon
      title="Profile"
      icon="person-circle-outline"
      text="Your tags, courses and mode toggles (friends, study, opt-in dating) are coming soon."
    >
      {me ? (
        <Text style={styles.email}>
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
      <ServerStatus />
    </ComingSoon>
  );
}

const styles = StyleSheet.create({
  email: {
    fontSize: font.small,
    color: colors.muted,
    textAlign: 'center',
    lineHeight: leading.small,
  },
});
