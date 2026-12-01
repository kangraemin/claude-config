import React from 'react';
import { StyleSheet, View } from 'react-native';
import { FrameContext, type Frame } from '../native';
import { colors } from '../theme';
// design-check --width=N 이 잠깐 바꿔 넓은 기기 폭을 흉내 낸다 (Fast Refresh 로 바로 반영)
import frameOverride from './designFrameWidth.json';

/** Figma 프레임(360×800, 상단 44·하단 34)과 같은 크기로 앱을 그린다 — 스크린샷을 1pt 단위로 대조하기 위한 픽스처 전용 */
export const FIGMA_FRAME: Frame = { width: 360, height: 800, insets: { top: 44, right: 0, bottom: 34, left: 0 } };

const DEFAULT_FRAME: Frame = { ...FIGMA_FRAME, width: frameOverride.width };

export function DesignFrame({ children, frame = DEFAULT_FRAME }: { children: React.ReactNode; frame?: Frame }) {
  return (
    <View style={styles.outer}>
      <View style={[styles.inner, { width: frame.width, height: frame.height }]}>
        <FrameContext.Provider value={frame}>{children}</FrameContext.Provider>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  outer: { flex: 1, backgroundColor: colors.grey800 },
  inner: { overflow: 'hidden', backgroundColor: colors.bg },
});
