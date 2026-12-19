import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { ActivityIndicator, StyleSheet, View } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { SessionProvider, useSession } from '@/lib/session';
import { colors } from '@/theme';

function RootStack() {
  const { status } = useSession();

  // Reading the tokens from secure storage takes a moment on a slow phone.
  if (status === 'starting') {
    return (
      <View style={styles.starting} accessibilityLabel="Loading Kindred">
        <ActivityIndicator color={colors.accent} size="large" />
      </View>
    );
  }

  const signedIn = status === 'signedIn';
  // Stack.Protected hides screens whose guard is false, so a signed-out student can only
  // reach the login screen, and a signed-in one never sees it.
  return (
    <Stack
      screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.background } }}
    >
      <Stack.Protected guard={signedIn}>
        <Stack.Screen name="(tabs)" />
      </Stack.Protected>
      <Stack.Protected guard={!signedIn}>
        <Stack.Screen name="login" />
      </Stack.Protected>
    </Stack>
  );
}

export default function RootLayout() {
  return (
    <SafeAreaProvider>
      <SessionProvider>
        <StatusBar style="dark" />
        <RootStack />
      </SessionProvider>
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  starting: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.background,
  },
});
