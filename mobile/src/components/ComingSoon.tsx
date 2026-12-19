import { Ionicons } from '@expo/vector-icons';
import type { ComponentProps, ReactNode } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { colors, font, leading, space } from '@/theme';

type Props = {
  title: string;
  icon: ComponentProps<typeof Ionicons>['name'];
  text: string;
  children?: ReactNode;
};

// Placeholder for tabs that come in a later slice, so navigation already feels complete.
export function ComingSoon({ title, icon, text, children }: Props) {
  return (
    <SafeAreaView style={styles.safe} edges={['top']}>
      <Text style={styles.title} accessibilityRole="header">
        {title}
      </Text>
      <View style={styles.body}>
        <Ionicons name={icon} size={40} color={colors.teal} />
        <Text style={styles.text}>{text}</Text>
        {children}
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.background, paddingHorizontal: space.xl },
  title: { fontSize: font.heading, fontWeight: '800', color: colors.ink, marginTop: space.lg },
  body: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: space.lg },
  text: {
    fontSize: font.body,
    color: colors.muted,
    textAlign: 'center',
    lineHeight: leading.body,
    maxWidth: 300,
  },
});
