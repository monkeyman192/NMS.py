import ctypes.wintypes as wintypes
import types
from contextlib import contextmanager
from ctypes import (
    POINTER,
    _Pointer,
    byref,
    c_bool,
    c_char,
    c_double,
    c_float,
    c_int16,
    c_int32,
    c_int64,
    c_ubyte,
    c_uint8,
    c_uint16,
    c_uint32,
    c_uint64,
    c_void_p,
    cast,
)
from ctypes import Structure as _Structure
from enum import IntEnum
from logging import getLogger
from typing import TYPE_CHECKING, Annotated, Generator, Generic, Type, TypeVar, get_args

from pymhf.core.hooking import Structure, function_hook, static_function_hook
from pymhf.core.memutils import _get_memview_with_size, map_struct
from pymhf.core.structs import ContainerStruct, Field, PartialStruct, Pattern
from pymhf.extensions.cpptypes import std
from pymhf.extensions.ctypes import c_arg_p, c_char_p, c_enum8, c_enum16, c_enum32
from pymhf.utils.winapi import get_filepath_from_handle

import nmspy.data.basic_types as basic
import nmspy.data.constants as constants
import nmspy.data.enums as enums
import nmspy.data.exported_types as nmse
import nmspy.data.nanovg as nvg
import nmspy.data.vulkan as vulkan

T = TypeVar("T", bound=basic.CTYPES)

# Exported functions

logger = getLogger(__name__)


class cGcInteractionData(nmse.cGcInteractionData):
    @function_hook("66 0F 6F 05 ? ? ? ? 33 C0 0F 11 01 48 89 41 ? 48 89 41 ? C3")
    def SetDefaults(self, this: "c_arg_p[cGcInteractionData]"): ...


class cTkSmartResHandle(PartialStruct):
    # This field is technically another type which just contains an int field, so we'll simplify it.
    miInternalHandle: Annotated[int, Field(c_int32, 0x0)]


class cTkTypedSmartResHandle(_Structure, Generic[T]):
    _template_type: Type[T]
    mHandle: cTkSmartResHandle
    if TYPE_CHECKING:
        mpPointer: _Pointer[T]

    def __class_getitem__(cls: Type["cTkTypedSmartResHandle"], type_: Type[T]):
        _cls: Type[cTkTypedSmartResHandle[T]] = types.new_class(f"cTkTypedSmartResHandle<{type_}>", (cls,))
        _cls._template_type = type_
        _cls._fields_ = [  # type: ignore
            ("mHandle", cTkSmartResHandle),
            ("_padding0x4", c_ubyte * 4),
            ("mpPointer", POINTER(type_)),
        ]
        return _cls


class cTkRefCntContainer(_Structure, Generic[T]):
    mRef: Annotated[int, c_int32]
    _template_type: Type[T]
    if TYPE_CHECKING:
        mPtr: _Pointer[T]

    def __class_getitem__(cls: Type["cTkRefCntContainer"], type_: Type[T]):
        _cls: Type[cTkRefCntContainer[T]] = types.new_class(f"cTkRefCntContainer<{type_}>", (cls,))
        _cls._template_type = type_
        _cls._fields_ = [  # type: ignore
            ("mPtr", POINTER(type_)),
            ("mRef", c_int32),
        ]
        return _cls


class cTkSharedPtr(_Structure, Generic[T]):
    _template_type: Type[T]
    if TYPE_CHECKING:
        mRefCntr: _Pointer[cTkRefCntContainer[T]]

    def __class_getitem__(cls: Type["cTkSharedPtr"], type_: Type[T]):
        _cls: Type[cTkSharedPtr[T]] = types.new_class(f"cTkSharedPtr<{type_}>", (cls,))
        _cls._template_type = type_
        _cls._fields_ = [  # type: ignore
            ("mRefCntr", POINTER(cTkRefCntContainer[type_])),
        ]
        return _cls


class FIOS2HANDLE(PartialStruct):
    mFH: Annotated[int, Field(c_uint32, 0x0)]

    @property
    def filename(self) -> str:
        return get_filepath_from_handle(self.mFH)


class XMLNode(Structure):
    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 48 83 EC ? 41 0F B6 E8 48 8B FA")
    def createXMLTopNode(
        self,
        result: "c_arg_p[XMLNode]",
        lpszName: c_uint64,
        isDeclaration: Annotated[bool, c_bool],
    ) -> Annotated[int, c_uint64]:  # XMLNode *
        ...

    @function_hook("40 53 55 57 41 54 41 57 48 81 EC ? ? ? ? 45 33 E4 41 0F B6 E9")
    def writeToFile(
        self,
        this: "c_arg_p[XMLNode]",
        filename: Annotated[str, c_char_p],
        encoding: Annotated[str, c_char_p],
        nFormat: c_uint8,
    ) -> Annotated[int, c_uint64]:
        # Writes the XMLNode to file. Return value is an integer indicating some status.
        # Return values are 0, 14 and 15.
        ...


@static_function_hook(
    "48 89 5C 24 ? 44 89 44 24 ? 48 89 54 24 ? 55 56 57 41 54 41 55 41 56 41 57 48 8D AC 24 ? ? ? ? 48 81 EC "
    "? ? ? ? B8"
)
def MiniDumpFunction(
    a1: c_uint64, a2: c_uint64, CurrentThreadId: wintypes.DWORD
) -> Annotated[int, c_uint64]: ...


class cTkResourceDescriptor(PartialStruct):
    maDescriptors: Annotated[basic.TkStd.tk_vector[basic.TkID0x20], 0x0]
    mSeed: Annotated[basic.cTkSeed, 0x10]
    mSecondarySeed: Annotated[basic.cTkSeed, 0x20]


class cTkResource(PartialStruct):
    _total_size_ = 0x1C0  # ?
    # __vftable: Annotated[c_uint64, Field(c_uint64, 0)]
    # Found in cTkResource::cTkResource and cEgGeometryResource::cEgGeometryResource
    miType: Annotated[c_enum32[enums.ResourceTypes], 0x8]
    msName: Annotated[basic.cTkFixedString[0x100], 0xC]
    mxFlags: Annotated[int, Field(c_int32, 0x110)]
    mHandle: Annotated[int, Field(c_int32, 0x118)]
    muRefCount: Annotated[int, Field(c_int32, 0x12C)]
    mbNoQuery: Annotated[bool, Field(c_bool, 0x131)]
    mbLoaded: Annotated[bool, Field(c_bool, 0x138)]
    mbReplaceWithDefault: Annotated[bool, Field(c_bool, 0x13B)]
    mDescriptor: Annotated[cTkResourceDescriptor, 0x190]
    muHotRequestNumber: Annotated[int, Field(c_uint16, 0x1C0)]

    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 48 83 EC ? C6 41 ? ? 48 8D 05")
    def cTkResource(
        self,
        this: "c_arg_p[cTkResource]",
        liType: Annotated[int, c_int32],
        lsName: c_arg_p[basic.cTkFixedString0x100],
        lxFlags: Annotated[int, c_int32],
    ): ...


class cEgRenderQueueEntry(PartialStruct):
    mRenderSpaceTransform: Annotated[basic.cTkMatrix34, 0x0]


class cEgRenderQueueBuffer(PartialStruct):
    mpFinalBuffer: Annotated[_Pointer[cEgRenderQueueEntry], 0x0]
    muNumEntries: Annotated[int, Field(c_int32, 0x48)]
    muCapacity: Annotated[int, Field(c_int32, 0x48)]


class TkGpuAddress(PartialStruct):
    mBuffer: Annotated[_Pointer[vulkan.VkBuffer_T], 0x0]
    mOffset: Annotated[int, Field(c_uint64, 0x8)]


class cTkRenderStateCache(PartialStruct):
    # Offsets found in cEgRenderer::DrawMeshes above vkCmdBindIndexBuffer
    mSetIndexBuffer: Annotated[_Pointer[vulkan.VkBuffer_T], 0x2F8]
    mSetIndexOffset: Annotated[int, Field(c_uint64, 0x300)]
    mSetIndexType: Annotated[int, Field(c_uint32, 0x308)]
    mpBoundIndexData: Annotated[TkGpuAddress, 0x7E0]


class cEgThreadableRenderCall(PartialStruct):
    class cRendererData(PartialStruct):
        _total_size_ = 0x290

    mRendererData: Annotated[cRendererData, 0x10]
    # Found in cEgRenderer::DrawMeshes at the top.
    mRenderStateCache: Annotated[cTkRenderStateCache, 0x290]
    _mpFunctionParams: Annotated[c_void_p, 0x2A0]

    @property
    def mpFunctionParams(self):
        return cast(self._mpFunctionParams, POINTER(cEgDrawGeometry))


class cEgDrawGeometry(PartialStruct):
    # These are found in cEgDrawGeometry::Draw as arguments to cEgRenderer::DrawRenderables
    mNodeType: Annotated[_Pointer[basic.TkID0x10], 0x8]

    @static_function_hook(
        "48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 48 81 EC ? ? ? ? 65 48 8B 04 25 ? ? ? ? 48 8D B1 ? ? ? "
        "? 48 8B BE ? ? ? ? 48 8B D9 48 8B 28 B8 ? ? ? ? 80 3C 28 ? 75 ? E8 ? ? ? ? B8 ? ? ? ? 48 89 34 28 "
        "80 BF ? ? ? ? ? 74 ? 48 8D 8F ? ? ? ? 41 B0 ? 33 D2 E8 ? ? ? ? 48 8B BB"
    )
    @staticmethod
    def Draw(
        lpData: c_arg_p[cEgThreadableRenderCall],
        # Not sure if the following args are real...
        a2: c_uint64,
        a3: c_uint64,
        a4: c_uint64,
    ): ...


class AK(Structure):
    class SoundEngine(Structure):
        @static_function_hook(exported_name="?RegisterGameObj@SoundEngine@AK@@YA?AW4AKRESULT@@_KPEBD@Z")
        @staticmethod
        def RegisterGameObj(
            in_GameObj: c_uint64,
            in_pszObjName: c_uint64,
        ) -> Annotated[int, c_int64]: ...

        @static_function_hook(
            exported_name=(
                "?PostEvent@SoundEngine@AK@@YAII_KIP6AXW4AkCallbackType@@PEAUAkCallbackInfo@@@ZPEAXIPEAUAkExt"
                "ernalSourceInfo@@I@Z"
            )
        )
        @staticmethod
        def PostEvent(
            in_ulEventID: Annotated[int, c_uint32],
            in_GameObjID: Annotated[int, c_uint64],
            in_uiFlags: Annotated[int, c_uint32] = 0,
            callback: Annotated[int, c_uint64] = 0,
            in_pCookie: Annotated[int, c_void_p] = 0,
            in_cExternals: Annotated[int, c_uint32] = 0,
            in_pExternalSources: Annotated[int, c_uint64] = 0,
            in_PlayingID: Annotated[int, c_uint32] = 0,
        ) -> Annotated[int, c_uint64]: ...


class cTkPersonalRNG(PartialStruct):
    mState0: Annotated[int, Field(c_uint32, 0x0)]
    mState1: Annotated[int, Field(c_uint32, 0x4)]

    @function_hook(
        "40 53 48 83 EC ? 48 8B D9 FF 15 ? ? ? ? 48 8B D0 48 B9 ? ? ? ? ? ? ? ? 48 C1 EA ? 48 33 D0 48 B8 ? "
        "? ? ? ? ? ? ? 48 0F AF D0 48 8B C2 48 C1 E8 ? 48 33 C2 48 0F AF C1 48 8B D0 48 C1 EA ? 48 33 D0 33 "
        "C0 85 D2 8B CA 0F 94 C0 C1 C9 ? 03 C2 89 03 48 8B C2 48 C1 E8 ? 33 C8 48 8B C3"
    )
    def cTkPersonalRNG(self, this: "c_arg_p[cTkPersonalRNG]"): ...


class TkAudioID(PartialStruct):
    mpacName: Annotated[str | None, Field(c_char_p, 0x0)]
    muID: Annotated[int, Field(c_uint32, 0x8)]
    mbValid: Annotated[bool, Field(c_bool, 0xC)]


class TkAudioObject(_Structure):
    mID: int
    _fields_ = [
        ("mID", c_uint64),
    ]


class cTkAudioManager(PartialStruct):
    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 56 48 83 EC ? 48 8B F1 48 8B C2")
    def Play_attenuated(
        self,
        this: "c_arg_p[cTkAudioManager]",
        lEvent: c_arg_p[TkAudioID],
        lPosition: c_arg_p[basic.cTkVector3],
        lObject: TkAudioObject,
        lAttenuationScale: Annotated[float, c_float],
    ) -> Annotated[bool, c_bool]: ...

    @function_hook("48 83 EC ? 33 C9 4C 8B D2 89 4C 24 ? 49 8B C0 48 89 4C 24 ? 45 33 C9")
    def Play(
        self,
        this: "c_arg_p[cTkAudioManager]",
        lEvent: c_arg_p[TkAudioID],
        lObject: TkAudioObject,
    ) -> Annotated[bool, c_bool]: ...

    @function_hook("4C 89 44 24 ? 55 53 56 57 41 55 41 56 48 8D 6C 24")
    def RegisterNamedAudioObject(
        self,
        this: "c_arg_p[cTkAudioManager]",
        result: c_arg_p[TkAudioObject],
        lObject: Annotated[int, c_uint64],
        lpObjectName: Annotated[str, c_char_p],
    ) -> Annotated[int, c_uint64]: ...  # TkAudioObject *


class cGcNGuiElement(PartialStruct):
    class eLayoutChangeEvent(IntEnum):
        Nothing = 0x0
        PositionMode = 0x1
        WidthMode = 0x2
        HeightMode = 0x3
        ConstrainMode = 0x4
        Size = 0x5
        Width = 0x6
        Height = 0x7
        Value = 0x8
        ColourPreset = 0x9

    mvParallaxOffset: Annotated[basic.Vector2f, 0x20]
    mpElementData: Annotated[_Pointer[nmse.cGcNGuiElementData], 0x48]
    meLayoutChangeEvent: Annotated[c_enum8[eLayoutChangeEvent], 0x52]

    @function_hook("48 83 EC ? 48 8B 41 ? 45 85 C0")
    def GetPosition(
        self,
        this: "c_arg_p[cGcNGuiElement]",
        result: c_arg_p[basic.Vector2f],
        lType: c_uint32,  # cGcNGuiElement::PositionType
    ) -> Annotated[int, c_uint64]:  # cTkVector2 *
        ...

    @function_hook("48 83 EC ? 4C 8B 59 ? 4C 8B D1")
    def SetPosition(
        self,
        this: "c_arg_p[cGcNGuiElement]",
        lPosition: c_arg_p[basic.Vector2f],
        lType: c_uint32,  # cGcNGuiElement::PositionType
    ): ...

    @function_hook("4C 8B DC 53 48 81 EC ? ? ? ? 49 89 6B ? 48 8B D9")
    def Render(self, this: "c_arg_p[cGcNGuiElement]"): ...


class cGcNGuiGraphic(cGcNGuiElement):
    mpGraphicData: Annotated[_Pointer[nmse.cGcNGuiGraphicData], 0x58]


class cGcNGuiText(cGcNGuiElement):
    # Found in cGcNGuiText::EditElement
    mpTextData: Annotated[
        _Pointer[nmse.cGcNGuiTextData],
        Field(_Pointer[nmse.cGcNGuiTextData], 0x188),
    ]

    @function_hook(
        "48 8B C4 48 89 58 ? 48 89 70 ? 48 89 78 ? 55 41 54 41 55 41 56 41 57 48 81 EC ? ? ? ? 0F 29 70 ? 48 "
        "8D A8 ? ? ? ? 48 83 E5 ? 48 8B 01"
    )
    def EditElement(self, this: "c_arg_p[cGcNGuiText]"): ...


class cGcNGuiTextSpecial(cGcNGuiText):
    @function_hook("48 89 5C 24 ? 55 57 41 54 48 83 EC ? 44 0F B6 A1")
    def SetText(self, this: "c_arg_p[cGcNGuiTextSpecial]", lacString: c_arg_p[basic.cTkFixedString0x200]): ...


class cTkHashedNGuiElement(PartialStruct):
    mID: Annotated[basic.TkID0x10, 0x0]
    mHash: Annotated[int, Field(c_uint64, 0x10)]

    def __init__(self, ID: str, type_: enums.eNGuiGameElementType):
        # Generate the hash as NMS does... This is RE'd from the game since the actual constructor function
        # is inlined so we can't just call it...
        buffer = basic.TkID0x10(ID)
        self.cTkHashedNGuiElement(byref(buffer), type_)

    @function_hook("4C 8B D9 45 8B D0")
    def cTkHashedNGuiElement(
        self,
        this: "c_arg_p[cTkHashedNGuiElement]",
        lID: c_arg_p[basic.TkID0x10],
        liType: Annotated[enums.eNGuiGameElementType, c_enum32[enums.eNGuiGameElementType]],
    ) -> Annotated[int, c_uint64]: ...


class cGcNGuiLayer(cGcNGuiElement):
    _total_size_ = 0x168
    # Found near the top of cGcNGuiLayer::AddElement
    mapElements: Annotated[basic.TkStd.tk_vector[_Pointer[cGcNGuiElement]], 0x58]
    mapLayerElements: Annotated["basic.TkStd.tk_vector[_Pointer[cGcNGuiLayer]]", 0x68]
    # Found in cGcNGuiLayer::cGcNGuiLayer
    mpLayerData: Annotated[_Pointer[nmse.cGcNGuiLayerData], 0x148]

    def FindTextRecursive(self, ID: str) -> cGcNGuiText | None:
        """Our own method to easily find a text element recursively."""
        lID = cTkHashedNGuiElement(ID, enums.eNGuiGameElementType.Text)
        addr = self.FindElementRecursive(byref(lID), enums.eNGuiGameElementType.Text)
        if addr:
            return map_struct(addr, cGcNGuiText)

    def FindTextSpecialRecursive(self, ID: str) -> cGcNGuiTextSpecial | None:
        """Our own method to easily find a special text element recursively."""
        lID = cTkHashedNGuiElement(ID, enums.eNGuiGameElementType.Text_Special)
        addr = self.FindElementRecursive(byref(lID), enums.eNGuiGameElementType.Text_Special)
        if addr:
            return map_struct(addr, cGcNGuiTextSpecial)

    def FindGraphicRecursive(self, ID: str) -> cGcNGuiElement | None:
        """Our own method to easily find a graphic element recursively."""
        lID = cTkHashedNGuiElement(ID, enums.eNGuiGameElementType.Graphic)
        addr = self.FindElementRecursive(byref(lID), enums.eNGuiGameElementType.Graphic)
        if addr:
            return map_struct(addr, cGcNGuiElement)

    def FindLayerRecursive(self, ID: str) -> "cGcNGuiLayer | None":
        """Our own method to easily find a layer element recursively."""
        lID = cTkHashedNGuiElement(ID, enums.eNGuiGameElementType.Layer)
        addr = self.FindElementRecursive(byref(lID), enums.eNGuiGameElementType.Layer)
        if addr:
            return map_struct(addr, cGcNGuiLayer)

    @function_hook("40 55 57 41 57 48 83 EC ? 4C 8B 89")
    def FindElementRecursive(
        self,
        this: "c_arg_p[cGcNGuiLayer]",
        lID: c_arg_p[cTkHashedNGuiElement],
        leType: Annotated[enums.eNGuiGameElementType, c_enum32[enums.eNGuiGameElementType]],
    ) -> Annotated[int, c_uint64]:  # cGcNGuiElement *
        ...

    @function_hook("48 8B C4 53 48 81 EC ? ? ? ? 48 89 78 ? 4C 8B D2")
    def LoadFromMetadata(
        self,
        this: "c_arg_p[cGcNGuiLayer]",
        lpacFilename: c_arg_p[basic.cTkFixedString[0x80]],
        lbUseCached: Annotated[bool, c_bool],
        a4: Annotated[bool, c_bool],
    ): ...

    @function_hook("48 89 5C 24 ? 48 89 74 24 ? 48 89 54 24 ? 57 48 81 EC ? ? ? ? 44 8B 51")
    def AddElement(
        self,
        this: "c_arg_p[cGcNGuiLayer]",
        lpElement: "c_arg_p[cGcNGuiLayer]",
        lbOnTheEnd: c_int64,
    ): ...

    @function_hook("48 89 5C 24 ? 57 48 83 EC ? 48 8B 99 ? ? ? ? 41 0F B6 F8 45 33 C0")
    def GetLayer(
        self,
        this: "c_arg_p[cGcNGuiLayer]",
        lID: c_arg_p[basic.TkID0x10],
        lbUseDefault: Annotated[bool, c_bool],
    ) -> Annotated[int, c_uint64]:  # cGcNGuiLayer *
        ...

    @function_hook(
        "48 89 5C 24 ? 57 48 83 EC ? 48 8B 99 ? ? ? ? 41 0F B6 F8 41 B8 ? ? ? ? 48 8D 4C 24 ? E8 ? ? ? ? 83 "
        "7B ? ? 7E ? 48 8B 50 ? 48 63 4B ? 48 FF C9 48 63 C2 48 23 C8 48 8B 43 ? 48 8B 04 C8 48 85 C0 74 ? "
        "0F 1F 80 ? ? ? ? 48 39 50 ? 75 ? 48 3B 50 ? 74 ? 48 8B 40 ? 48 85 C0 75 ? 33 C0 48 8D 0D ? ? ? ? 40 "
        "84 FF 48 0F 45 C1 48 8B 5C 24 ? 48 83 C4 ? 5F C3 48 8B 58 ? 48 85 DB 74 ? 48 8B 0B 48 8B 51 ? 48 8B "
        "CB FF D2 83 F8 ? 75 ? 48 8B C3 48 8B 5C 24 ? 48 83 C4 ? 5F C3 CC CC CC CC CC CC CC CC 48 89 5C 24 ? "
        "57 48 83 EC ? 48 8D B9"
    )
    def GetGraphic(
        self,
        this: "c_arg_p[cGcNGuiLayer]",
        lID: c_arg_p[basic.TkID0x10],
        lbUseDefault: Annotated[bool, c_bool],
    ) -> Annotated[int, c_uint64]:  # cGcNGuiGraphic *
        ...

    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 48 83 EC ? 48 8B F9 E8 ? ? ? ? 33 ED")
    def cGcNGuiLayer(self, this: "c_arg_p[cGcNGuiLayer]"): ...

    @function_hook("48 89 5C 24 ? 57 48 83 EC ? 48 8B 99 ? ? ? ? 41 0F B6 F8 41 B8 02 00 00 00")
    def GetTextSpecial(
        self,
        this: "c_arg_p[cGcNGuiLayer]",
        lID: c_arg_p[basic.TkID0x10],
        lbUseDefault: Annotated[bool, c_bool],
    ) -> Annotated[int, c_uint64]:  # cGcNGuiTextSpecial *
        ...


class cGcNGui(PartialStruct):
    mRoot: Annotated[cGcNGuiLayer, 0x0]


class cTkNGuiElementID(PartialStruct):
    # Assuming the same as 4.13
    miCounter: Annotated[int, Field(c_int64, 0x0)]
    miBase: Annotated[int, Field(c_uint64, 0x8)]
    miFrameRenderTracker: Annotated[int, Field(c_int32, 0x10)]
    miPerFrameUseCount: Annotated[int, Field(c_int32, 0x10)]


# class cTkUiDataMap(Structure, Generic[T]):
#     _template_type: Type[T]

#     maUiData: basic.TkStd.tk_vector[T]
#     maElementIndices: basic.TkStd.tk_vector[cTkNGuiElementID]

#     def __class_getitem__(cls: type["cTkUiDataMap"], key: T):
#         _cls: type["cTkUiDataMap"] = types.new_class(f"cTkUiDataMap<{key}>", (cls,))
#         _cls._template_type = key
#         _cls._fields_ = [
#             ("maUiData", basic.TkStd.tk_vector[key]),
#             ("maElementIndices", basic.TkStd.tk_vector[cTkNGuiElementID]),
#         ]
#         return _cls


class cTkNGuiElementData(Structure):
    pass


class cTkNGui(PartialStruct):
    # mElementDataMap: Annotated[cTkUiDataMap[cTkNGuiElementData], 0x70]
    # maLayerStack: Annotated[basic.TkStd.tk_vector[cTkNGuiLayer], 0xB8]

    @function_hook(
        "48 8B C4 48 89 58 ? 48 89 70 ? 48 89 78 ? 55 41 54 41 55 41 56 41 57 48 81 EC ? ? ? ? 0F 29 70 ? 0F "
        "29 78 ? 48 8D A8 ? ? ? ? 48 83 E5 ? F3 0F 10 0D"
    )
    def DoElement(
        self,
        this: "c_arg_p[cTkNGui]",
        liTextType: Annotated[int, c_int32],
        liGraphicType: Annotated[int, c_int32],
        lpacText: Annotated[str, c_char_p],
        leSize: Annotated[int, c_int32],  # eNGuiSizeType
        lfSizeX: Annotated[float, c_float],
        lfSizeY: Annotated[float, c_float],
        lbBeginLayer: Annotated[bool, c_bool],
        lfMaxSizeX: Annotated[float, c_float],
    ) -> Annotated[int, c_uint64]: ...


class cGcNGuiGame(cTkNGui):
    pass


class cGcShipHUD(PartialStruct):
    # The following offset is found from cGcShipHUD::RenderHeadsUp below the 2nd
    # cGcNGuiLayer::FindElementRecursive call.
    miSelectedPlanet: Annotated[int, Field(c_uint32, 0x23BF0)]
    meSelectedPlanetLabelState: Annotated[int, Field(c_uint32, 0x23BF4)]
    mbSelectedPlanetPanelVisible: Annotated[bool, Field(c_bool, 0x23C00)]

    # The following offsets are found by searching for "UI\\HUD\\SHIP\\MAINSCREEN.MXML"
    mMainScreenGUI: Annotated[cGcNGui, 0x27680]
    mHeadsUpGUI: Annotated[cGcNGui, 0x27C40]
    mSystemMapGUI: Annotated[cGcNGui, 0x280C8]

    # hud_root: Annotated[int, Field(c_ulonglong, 0x27F70)]  # TODO: Fix

    @function_hook(
        "48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 41 56 48 83 EC ? 0F 29 74 24 ? 48 8B F1 E8"
    )
    def cGcShipHUD(self, this: "c_arg_p[cGcShipHUD]"): ...

    @function_hook("48 89 5C 24 ? 56 57 41 54 41 55 41 57 48 81 EC ? ? ? ? 48 8B D9")
    def LoadData(self, this: "c_arg_p[cGcShipHUD]"): ...

    @function_hook("40 55 56 41 55 48 8D AC 24 ? ? ? ? 48 81 EC ? ? ? ? 48 8B F1 48 8B 0D")
    def RenderHeadsUp(self, this: "c_arg_p[cGcShipHUD]"): ...

    @function_hook(
        "48 89 5C 24 ? 4C 89 44 24 ? 55 56 57 41 54 41 55 41 56 41 57 48 8D AC 24 ? ? ? ? 48 81 EC ? ? ? ? "
        "48 8B 05"
    )
    def ReadPlanetStats(
        self,
        this: "c_arg_p[cGcShipHUD]",
        lbCompactDisplay: Annotated[bool, c_bool],
        lName: c_arg_p[basic.cTkFixedString0x200],
        lDiscoverer: c_arg_p[basic.cTkFixedString0x200],
        lDistance: c_arg_p[basic.cTkFixedString0x200],
        lbGPSOnPlanet: Annotated[bool, c_bool],
        lbOwned: c_arg_p[c_bool],
        lpfDistance: c_arg_p[c_float],
    ): ...


class cTkStopwatch(Structure):
    @function_hook("48 83 EC ? 48 8B 11 0F 29 74 24")
    def GetDurationInSeconds(self, this: "c_arg_p[cTkStopwatch]") -> Annotated[float, c_float]: ...


class cGcNameGenerator(Structure):
    @function_hook(
        "4C 89 4C 24 ? 4C 89 44 24 ? 48 89 4C 24 ? 55 53 56 57 41 54 41 55 41 56 41 57 48 8D AC 24 ? ? ? ? "
        "48 81 EC ? ? ? ? 44 8B D2"
    )
    def GeneratePlanetName(
        self,
        this: "c_arg_p[cGcNameGenerator]",
        lu64Seed: Annotated[int, c_uint64],
        lResult: c_arg_p[basic.cTkFixedString[0x7F]],
        lLocResult: c_arg_p[basic.cTkFixedString[0x7F]],
    ): ...

    @function_hook("48 89 5C 24 ? 55 56 57 41 56 41 57 48 8D 6C 24 ? 48 81 EC ? ? ? ? 48 8B F9")
    def GenerateGalacticRegionName(
        self,
        this: "c_arg_p[cGcNameGenerator]",
        lu64Seed: Annotated[int, c_uint64],
        lResult: c_arg_p[basic.cTkFixedString[0x7F]],
        lLocResult: c_arg_p[basic.cTkFixedString[0x7F]],
    ): ...

    @function_hook(
        "44 89 4C 24 ? 4C 89 44 24 ? 48 89 54 24 ? 48 89 4C 24 ? 55 53 56 57 41 54 41 55 41 56 41 57 48 8D "
        "AC 24"
    )
    def GenerateSpacePoiName(
        self,
        this: "c_arg_p[cGcNameGenerator]",
        a2: Annotated[int, c_uint64],
        a3: Annotated[int, c_int64],
        lPoiType: Annotated[enums.cGcSpacePoiType, c_enum32[enums.cGcSpacePoiType]],
        a5: Annotated[int, c_int32],
        a6: Annotated[int, c_int64],
        lLocResult: c_arg_p[basic.cTkFixedString[0x7F]],
    ): ...
    @function_hook("48 89 5C 24 18 4C 89 4C 24 20 55 56 57 41 54 41 55 41 56 41 57 48 8D AC 24 60 FE")
    def GenerateSolarSystemName(
        self,
        this: "c_arg_p[cGcNameGenerator]",
        lu64Seed: c_uint64,
        lResult: c_arg_p[basic.cTkFixedString[0x7F]],
        lLocResult: c_arg_p[basic.cTkFixedString[0x7F]],
    ) -> Annotated[int, c_uint64]:
        """Returns the name for a SolarSystem, given it's seed.
        SolarSystem seeds are the same as their UA's.
        """
        ...


class cGcRealityManager(PartialStruct):
    mpData: Annotated[_Pointer[nmse.cGcRealityManagerData], 0x0]
    mpSubstanceTable: Annotated[_Pointer[nmse.cGcSubstanceTable], 0x8]
    mpTechnologyTable: Annotated[_Pointer[nmse.cGcTechnologyTable], 0x10]
    mpProductTable: Annotated[_Pointer[nmse.cGcProductTable], 0x18]
    mpBasePartProductTable: Annotated[_Pointer[nmse.cGcProductTable], 0x20]
    mpModularCustomisationProductTable: Annotated[_Pointer[nmse.cGcProductTable], 0x28]
    mpProceduralProductTable: Annotated[_Pointer[nmse.cGcProceduralProductTable], 0x30]
    mpProceduralTechTable: Annotated[_Pointer[nmse.cGcProceduralTechnologyTable], 0x38]
    mpLegacyItemsTable: Annotated[_Pointer[nmse.cGcLegacyItemTable], 0x40]
    mpTechBoxProductTable: Annotated[_Pointer[nmse.cGcTechBoxTable], 0x48]
    mpConsumableItemTable: Annotated[_Pointer[nmse.cGcConsumableItemTable], 0x50]
    mpRecipeTable: Annotated[_Pointer[nmse.cGcRecipeTable], 0x58]
    mpStoriesTable: Annotated[_Pointer[nmse.cGcStoriesTable], 0x60]
    mpLeftHandedVRIconReplacementTable: Annotated[_Pointer[nmse.cTkReplacementResourceTable], 0x68]
    mpItemDescriptionOverrideTable: Annotated[_Pointer[nmse.cGcStoriesTable], 0x70]
    mpMaintenanceOverrideTable: Annotated[_Pointer[nmse.cGcMaintenanceOverrideTable], 0x78]
    mpFishTable: Annotated[_Pointer[nmse.cGcFishTable], 0x80]
    mpBaitTable: Annotated[_Pointer[nmse.cGcBaitTable], 0x88]
    mpGameTableDiceDataTable: Annotated[_Pointer[nmse.cGcGameTableDiceDataTable], 0x90]
    mpRewardTable: Annotated[_Pointer[nmse.cGcRewardTable], 0x98]
    mpDiscoveryRewardLookupTable: Annotated[_Pointer[nmse.cGcDiscoveryRewardLookupTable], 0xA0]
    mpStatRewardsTable: Annotated[_Pointer[nmse.cGcStatRewardsTable], 0xA8]
    mpPetBattlerMovesTable: Annotated[_Pointer[nmse.cGcPetBattlerMovesTable], 0xB0]
    mpPetBattlerMoveSetTable: Annotated[_Pointer[nmse.cGcPetBattlerMoveSetTable], 0xB8]
    mpPetShopItemTable: Annotated[_Pointer[nmse.cGcPetShopItemTable], 0xC0]
    mpSpacePoiTable: Annotated[_Pointer[nmse.cGcSpacePoiTable], 0xC8]
    mpMissionTable: Annotated[_Pointer[nmse.cGcMissionTable], 0xD0]
    mpNPCMissionTable: Annotated[_Pointer[nmse.cGcMissionTable], 0xD8]
    mpWikiMissionTable: Annotated[_Pointer[nmse.cGcMissionTable], 0xE0]
    mpCoreMissionTable: Annotated[_Pointer[nmse.cGcMissionTable], 0xE8]
    mpTutorialMissionTable: Annotated[_Pointer[nmse.cGcMissionTable], 0xF0]
    mpAtlasPathTable: Annotated[_Pointer[nmse.cGcMissionTable], 0xF8]
    mpRecurringMissionTable: Annotated[_Pointer[nmse.cGcMissionTable], 0x100]
    mpCommunityMissionTable: Annotated[_Pointer[nmse.cGcMissionTable], 0x108]
    mpFleetMissionTable: Annotated[_Pointer[nmse.cGcMissionTable], 0x110]
    mpWaterMissionTable: Annotated[_Pointer[nmse.cGcMissionTable], 0x118]
    mpMultiplayerMissionTable: Annotated[_Pointer[nmse.cGcMissionTable], 0x120]
    mpCorvetteMissionTable: Annotated[_Pointer[nmse.cGcMissionTable], 0x128]
    mpBaseComputerMissionTable: Annotated[_Pointer[nmse.cGcMissionTable], 0x130]
    mpPlanetProcMissionTable: Annotated[_Pointer[nmse.cGcMissionTable], 0x138]
    mpDisablingConditionsTable: Annotated[_Pointer[nmse.cGcMissionTable], 0x140]
    mpSpacePOIMissionTable: Annotated[_Pointer[nmse.cGcMissionTable], 0x148]
    mpSpaceOutpostMissionTable: Annotated[_Pointer[nmse.cGcMissionTable], 0x150]
    mpSeasonalMissionTable: Annotated[_Pointer[nmse.cGcMissionTable], 0x158]
    mpSeasonalBespokeMissionTable: Annotated[_Pointer[nmse.cGcMissionTable], 0x160]
    mpSentinelSettlementMissionTable: Annotated[_Pointer[nmse.cGcMissionTable], 0x168]
    mpStatStoriesMissionTable: Annotated[_Pointer[nmse.cGcMissionTable], 0x170]
    mpPirateMissionTable: Annotated[_Pointer[nmse.cGcMissionTable], 0x178]
    mpStartedOnUseMissionTable: Annotated[_Pointer[nmse.cGcMissionTable], 0x180]
    mpNPCBuildersMissionTable: Annotated[_Pointer[nmse.cGcMissionTable], 0x188]
    mpSwarmMissionTable: Annotated[_Pointer[nmse.cGcMissionTable], 0x190]
    mpDeprecatedMissionTable: Annotated[_Pointer[nmse.cGcMissionTable], 0x198]
    mpModMissionTable: Annotated[_Pointer[nmse.cGcMissionTable], 0x1A0]
    mpMissionSchedulesTable: Annotated[_Pointer[nmse.cGcMissionSchedulesTable], 0x1A8]
    mpMissionCommunityData: Annotated[_Pointer[nmse.cGcMissionCommunityData], 0x1B0]
    mpInventoryTable: Annotated[_Pointer[nmse.cGcInventoryTable], 0x1B8]
    mpMaintenanceGroupsTable: Annotated[_Pointer[nmse.cGcMaintenanceGroupsTable], 0x1C0]
    mpUnlockableTrees: Annotated[_Pointer[nmse.cGcUnlockableTrees], 0x1F0]
    mpEmotesList: Annotated[_Pointer[nmse.cGcPlayerEmoteList], 0x1F8]
    mpPlayerDamageTable: Annotated[_Pointer[nmse.cGcPlayerDamageTable], 0x200]
    mpPurchaseableBuildingBlueprints: Annotated[_Pointer[nmse.cGcPurchaseableBuildingBlueprints], 0x208]
    mpPurchaseableSpecials: Annotated[_Pointer[nmse.cGcPurchaseableSpecials], 0x210]
    mpHistoricalSeasonDataTable: Annotated[_Pointer[nmse.cGcHistoricalSeasonDataTable], 0x218]
    mpUnlockableSeasonRewards: Annotated[_Pointer[nmse.cGcUnlockableSeasonRewards], 0x220]
    mpUnlockableTwitchRewards: Annotated[_Pointer[nmse.cGcUnlockableTwitchRewards], 0x228]
    mpUnlockablePlatformRewards: Annotated[_Pointer[nmse.cGcUnlockablePlatformRewards], 0x230]
    mpSettlementPerksTable: Annotated[_Pointer[nmse.cGcSettlementPerksTable], 0x238]
    mpWiki: Annotated[_Pointer[nmse.cGcWiki], 0x248]
    mpItemCostTable: Annotated[_Pointer[nmse.cGcItemCostTable], 0x280]
    mpTradingClassTable: Annotated[_Pointer[nmse.cGcTradingClassTable], 0x288]
    mpCostTable: Annotated[_Pointer[nmse.cGcCostTable], 0x290]
    mpPlayerWeaponPropertiesTable: Annotated[_Pointer[nmse.cGcPlayerWeaponPropertiesTable], 0x298]
    mpCombatEffectsTable: Annotated[_Pointer[nmse.cGcCombatEffectsTable], 0x2A0]
    mpPlayerTitleData: Annotated[_Pointer[nmse.cGcPlayerTitleData], 0x2A8]

    mpGalacticMapIcons: Annotated[_Pointer[nmse.cGcGalaxyInfoIcons], 0xCA0]
    mpAlienWords: Annotated[_Pointer[nmse.cGcAlienSpeechTable], 0xCA8]
    # Found right at the top of cGcRealityManager::Construct
    mNameGenerator: Annotated[cGcNameGenerator, 0xCB0]
    mapRepairTechs: Annotated[basic.TkStd.tk_vector[_Pointer[nmse.cGcTechnology]], 0xD78]
    mapAlienPuzzleTables: Annotated[
        basic.TkStd.tk_vector[std.pair[_Pointer[nmse.cGcAlienPuzzleTable], c_int32]], 0xD88
    ]
    mpDialogClearanceTable: Annotated[_Pointer[nmse.cGcDialogClearanceTable], 0xD98]
    maDynamicHazardProtectionIcons: Annotated[
        tuple[nmse.cTkTextureResource, ...], Field(nmse.cTkTextureResource * 7, 0xDA0)
    ]

    @function_hook("40 55 53 56 57 41 54 41 55 41 56 48 8D AC 24 ? ? ? ? 48 81 EC ? ? ? ? 4C 8B E1")
    def Construct(self, this: "c_arg_p[cGcRealityManager]"): ...

    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 48 83 EC ? 48 8B F9 33 ED 48 89 A9")
    def cGcRealityManager(self, this: "c_arg_p[cGcRealityManager]"): ...

    @function_hook("48 89 54 24 ? 48 89 4C 24 ? 55 53 57 48 8D AC 24 ? ? ? ? B8")
    def GenerateProceduralProduct(
        self,
        this: "c_arg_p[cGcRealityManager]",
        lProcProdID: c_arg_p[basic.TkID0x10],
    ) -> Annotated[int, c_uint64]:  # cGcProductData *
        ...

    @function_hook("4C 89 4C 24 ? 44 88 44 24 ? 48 89 54 24 ? 48 89 4C 24 ? 55")
    def GenerateProceduralTechnology(
        self,
        this: "c_arg_p[cGcRealityManager]",
        lProcTechID: c_arg_p[basic.TkID0x10],
        lbExampleForWiki: Annotated[bool, c_bool],
    ) -> Annotated[int, c_uint64]:  # cGcProductData *
        ...

    @static_function_hook(
        "40 53 48 83 EC ? 4C 8B 01 48 8B D9 4D 85 C0 0F 84 ? ? ? ? 48 C7 C0 ? ? ? ? 0F 1F 40 ? 48 FF C0 41 "
        "80 3C 00 ? 75 ? 85 C0 7E ? 48 8D 44 24 ? 48 C7 44 24 ? ? ? ? ? 48 89 44 24 ? 48 8D 8C 24 ? ? ? ? BA"
    )
    @staticmethod
    def LoadTexture(lResource: c_arg_p[nmse.cTkTextureResource]): ...


class cGcInventoryStore(PartialStruct):
    _total_size_ = 0x248

    mxValidSlots: Annotated[
        tuple[basic.cTkBitArray[c_uint64, 16], ...],  # type: ignore
        Field(basic.cTkBitArray[c_uint64, 16] * 16, 0x0),
    ]
    miWidth: Annotated[int, Field(c_int16, 0x80)]
    miHeight: Annotated[int, Field(c_int16, 0x82)]
    miCapacity: Annotated[int, Field(c_int16, 0x84)]
    mStore: Annotated[basic.TkStd.tk_vector[nmse.cGcInventoryElement], 0x88]
    mStoreHistory: Annotated[basic.TkStd.tk_vector[nmse.cGcInventoryElement], 0x98]
    meStackSizeGroup: Annotated[c_enum16[enums.cGcInventoryStackSizeGroup], 0xB8]
    maSpecialSlots: Annotated[basic.TkStd.tk_vector[nmse.cGcInventorySpecialSlot], 0xC0]
    maBaseStats: Annotated[basic.TkStd.tk_vector[nmse.cGcInventoryBaseStatEntry], 0xD0]
    mLayoutDescriptor: Annotated[nmse.cGcInventoryLayout, 0xE0]
    mbAutoMaxEnabled: Annotated[bool, Field(c_bool, 0xF8)]
    mClass: Annotated[c_enum32[enums.cGcInventoryClass], 0x100]
    # Name of the inventory. This will often be empty and will be BLD_STORAGE_NAME for building inventories.
    mInventoryName: Annotated[basic.cTkFixedString0x100, 0x104]

    @function_hook(
        "48 89 5C 24 ? 57 48 83 EC ? 33 FF 0F 57 C0 0F 11 01 48 8B D9 0F 11 41 ? 0F 11 41 ? 0F 11 41"
    )
    def cGcInventoryStore(self, this: "c_arg_p[cGcInventoryStore]"): ...

    @function_hook("48 89 5C 24 ? 48 89 74 24 ? 55 57 41 56 48 8D 6C 24 ? 48 81 EC ? ? ? ? 41 0F 10 00")
    def Add(
        self,
        this: "c_arg_p[cGcInventoryStore]",
        result: c_arg_p[nmse.cGcInventoryIndex],
        lItem: c_arg_p[nmse.cGcInventoryElement],
    ): ...

    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 54 24 ? 56 57 41 56 48 83 EC ? 48 8B B9")
    def Remove(
        self,
        this: "c_arg_p[cGcInventoryStore]",
        lIndex: nmse.cGcInventoryIndex,
        liAmountOverride: Annotated[int, c_int32],
    ): ...

    @function_hook(
        "48 89 5C 24 ? 48 89 74 24 ? 57 48 83 EC ? 48 8B 99 ? ? ? ? 48 8B F2 8B 81 ? ? ? ? 48 8D 3C 40 48 C1 "
        "E7 ? 48 03 FB 48 3B DF 74 ? 90 48 8D 53"
    )
    def GetElement(self, this: "c_arg_p[cGcInventoryStore]", lIndex: c_arg_p[nmse.cGcInventoryIndex]): ...


class cGcUniverseAddressData(nmse.cGcUniverseAddressData):
    @classmethod
    def from_UA(cls, ua: int):
        # TODO: Add
        pass

    def to_UA(self) -> int:
        # Generate the Universe address 64 bit representation of this address.
        iteration = min(self.RealityIndex, 0xFF)
        solar_index = min(self.GalacticAddress.SolarSystemIndex, 0xFFF)
        return (
            (self.GalacticAddress.VoxelX & 0xFFF)
            | ((self.GalacticAddress.VoxelZ & 0xFFF) << 12)
            | ((self.GalacticAddress.VoxelY & 0xFF) << 24)
            | (iteration << 32)
            | (solar_index << 40)
            | (self.GalacticAddress.PlanetIndex) << 52
        )


class CustomisationData(PartialStruct):
    # All found in cGcResourceCustomisation::CreateGenerationTask
    mResourceSeed: Annotated[basic.cTkSeed, 0x0]
    mDescriptors: Annotated[basic.TkStd.tk_vector[basic.TkID0x20], 0x10]
    mTextureOptions: Annotated[nmse.cTkProceduralTextureChosenOptionList, 0x20]

    mbUseLegacyColourPalettes: Annotated[bool, Field(c_bool, 0x70)]
    mbEditedColours: Annotated[bool, Field(c_bool, 0x71)]
    mEditColours: Annotated[nmse.cGcPlanetColourData, 0x90]
    mFinalColours: Annotated[nmse.cGcPlanetColourData, 0x1C90]
    mfScale: Annotated[float, Field(c_float, 0x3890)]


class cGcResourceCustomisation(PartialStruct):
    _total_size_ = 0x3AE0

    mResourceCustomisation: Annotated[CustomisationData, 0x0]
    mForcedTextureName: Annotated[basic.TkID0x20, 0x3900]

    @function_hook("48 8B C4 48 89 58 ? 48 89 68 ? 48 89 70 ? 57 48 81 EC ? ? ? ? 48 8B F2 49 8B F8")
    def CreateGenerationTask(
        self,
        this: "c_arg_p[cGcResourceCustomisation]",
        lpResourceHandle: c_arg_p[cTkSmartResHandle],
        lpResourceFilename: Annotated[str, c_char_p],
        lbCopyOptions: Annotated[bool, c_bool],
    ) -> Annotated[int, c_uint64]: ...


class cGcPlayerState(PartialStruct):
    # Found at the top of cGcPlayerState::cGcPlayerState
    mNameWithTitle: Annotated[basic.cTkFixedString0x100, 0x0]
    mGameStartLocation1: Annotated[nmse.cGcUniverseAddressData, 0x830]
    mGameStartLocation2: Annotated[nmse.cGcUniverseAddressData, 0x848]
    mLocation: Annotated[nmse.cGcUniverseAddressData, 0x860]
    mPrevLocation: Annotated[nmse.cGcUniverseAddressData, 0x878]

    # Found near the top of cGcPlayerState::SaveToData
    miShield: Annotated[int, Field(c_int32, 0x890)]
    miHealth: Annotated[int, Field(c_int32, 0x894)]
    miShipHealth: Annotated[int, Field(c_int32, 0x898)]
    muUnits: Annotated[int, Field(c_uint32, 0x89C)]
    muNanites: Annotated[int, Field(c_uint32, 0x8A0)]
    muSpecials: Annotated[int, Field(c_uint32, 0x8A4)]
    # Found in cGcPlayerState::cGcPlayerState
    mInventories: Annotated[tuple[cGcInventoryStore, ...], Field(cGcInventoryStore * 0x21, 0x910)]
    mVehicleInventories: Annotated[tuple[cGcInventoryStore, ...], Field(cGcInventoryStore * 0x7, 0x5468)]
    mVehicleTechInventories: Annotated[tuple[cGcInventoryStore, ...], Field(cGcInventoryStore * 0x7, 0x6460)]

    mShipInventories: Annotated[tuple[cGcInventoryStore, ...], Field(cGcInventoryStore * 0xC, 0x7458)]
    mShipInventoriesCargo: Annotated[tuple[cGcInventoryStore, ...], Field(cGcInventoryStore * 0xC, 0x8FC8)]
    mShipInventoriesTechOnly: Annotated[tuple[cGcInventoryStore, ...], Field(cGcInventoryStore * 0xC, 0xAB28)]

    # Found in cGcPlayerState::LoadFromData a little bit above the POLICESHIP.SCENE.MBIN, a few lines above
    # the assignment of something to 12LL.
    # The actual value is this one found - 0x10
    mShipResources: Annotated[
        tuple[nmse.cGcResourceElement, ...],
        Field(nmse.cGcResourceElement * 0xC, 0x17EE0),
    ]

    # Found in cGcPlayerShipOwnership::SpawnNewShip
    miPrimaryShip: Annotated[int, Field(c_uint32, 0x182A0)]

    # Found in cGcPlayerState::cGcPlayerState above the loop over something 5 times. Around line 220.
    mPhotoModeSettings: Annotated[nmse.cGcPhotoModeSettings, 0x1AB20]
    maTeleportEndpoints: Annotated[std.vector[nmse.cGcTeleportEndpoint], 0x1AB70]

    mHoloExplorerInteraction: Annotated[cGcInteractionData, 0x1AD60]
    mHoloScepticInteraction: Annotated[cGcInteractionData, 0x1AD80]
    mHoloNooneInteraction: Annotated[cGcInteractionData, 0x1ADA0]
    mNetworkPlayerInteraction: Annotated[cGcInteractionData, 0x1ADC0]
    # Directly below the calls to cGcInteractionData::SetDefaults in cGcPlayerState::cGcPlayerState
    maCustomShipNames: Annotated[
        tuple[basic.cTkFixedString0x20, ...],
        Field(basic.cTkFixedString0x20 * 0xC, 0x1AE03),
    ]

    # Found in cGcPlayerState::ClearIsOnOtherSideOfPortal, a BIT below a call to
    # cGcNameGenerator::GenerateSpaceStationName, before the two nested if
    # statements. Around line 215.
    mbOnOtherSideOfPortal: Annotated[bool, Field(c_bool, 0x1B09C)]

    # This can be found in cGcPlayerShipOwnership::UpdateMeshRefresh when calling
    # cGcResourceCustomisation::CreateGenerationTask
    mCustomisationData: Annotated[
        tuple[cGcResourceCustomisation, ...],
        Field(cGcResourceCustomisation * 0x1A, 0x1D8F0),
    ]

    @function_hook(
        "48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 41 54 41 55 41 56 41 57 48 83 EC ? 45 33 ED 0F 29 74 24"
    )
    def cGcPlayerState(self, this: "c_arg_p[cGcPlayerState]"): ...

    @function_hook(
        "48 89 5C 24 ? 57 48 83 EC ? 44 8B 81 ? ? ? ? 48 8B D9 66 0F 6F 05 ? ? ? ? 41 8B C0 F7 D0 48 C7 44 "
        "24 ? ? ? ? ? 3B D0 8B FA F3 0F 7F 44 24 ? 0F 42 C2 45 33 C9 44 03 C0 48 8D 54 24 ? 44 89 81 ? ? ? ? "
        "48 8B 0D ? ? ? ? 48 81 C1 ? ? ? ? E8 ? ? ? ? 85 FF 7E ? 48 8B 0D"
    )
    def AwardUnits(
        self,
        this: "c_arg_p[cGcPlayerState]",
        liChange: Annotated[int, c_int32],
    ) -> Annotated[int, c_uint64]: ...

    @function_hook(
        "48 89 5C 24 ? 57 48 83 EC ? 44 8B 81 ? ? ? ? 48 8B D9 66 0F 6F 05 ? ? ? ? 41 8B C0 F7 D0 48 C7 44 "
        "24 ? ? ? ? ? 3B D0 8B FA F3 0F 7F 44 24 ? 0F 42 C2 45 33 C9 44 03 C0 48 8D 54 24 ? 44 89 81 ? ? ? ? "
        "48 8B 0D ? ? ? ? 48 81 C1 ? ? ? ? E8 ? ? ? ? 85 FF 7E ? 4C 8B 15"
    )
    def AwardNanites(
        self,
        this: "c_arg_p[cGcPlayerState]",
        liChange: Annotated[int, c_int32],
    ) -> Annotated[int, c_uint64]: ...

    @function_hook("89 54 24 ? 4C 8B DC 48 83 EC")
    def StoreCurrentSystemSpaceStationEndpoint(
        self,
        this: "c_arg_p[cGcPlayerState]",
        a2: c_int32,
    ): ...

    @function_hook("48 8B C4 44 89 40 ? 53 55 56 57 41 54")
    def GetStatValue(
        self,
        this: "c_arg_p[cGcPlayerState]",
        leStat: Annotated[enums.cGcStatsTypes, c_enum32[enums.cGcStatsTypes]],
        leLookupType: c_int32,  # ItemLookupType
        leBaseStat: Annotated[enums.cGcStatsTypes, c_enum32[enums.cGcStatsTypes]],
        lbIgnoreAdjacencyBonus: Annotated[bool, c_bool],
        lbIgnoreInventoryBonus: Annotated[bool, c_bool],
        lpPrimaryInventory: c_arg_p[cGcInventoryStore * 0x21],
        lpTechInventory: c_arg_p[cGcInventoryStore],
    ) -> Annotated[float, c_float]: ...

    @function_hook(
        "48 8B C4 48 89 50 ? 48 89 48 ? 55 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 48 89 58 ? 48 89 70 ? 48 8B F2"
    )
    def SaveToData(self, this: "c_arg_p[cGcPlayerState]", lData: c_arg_p[nmse.cGcPlayerStateData]): ...

    @function_hook("44 88 4C 24 ? 4C 89 44 24 ? 48 89 54 24 ? 48 89 4C 24 ? 55 41 54")
    def LoadFromData(
        self,
        this: "c_arg_p[cGcPlayerState]",
        lData: c_arg_p[nmse.cGcPlayerStateData],
        a3: c_uint64,
        lbNetworkClientLoad: Annotated[bool, c_bool],
        lbIsLoadingForReset: Annotated[bool, c_bool],
        a6: c_uint32,
    ): ...

    @function_hook(
        "48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 41 54 41 56 41 57 48 83 EC ? 48 8D 99 ? ? ? "
        "? 4D 8B F8"
    )
    def PackageTechnology(
        self,
        this: "c_arg_p[cGcPlayerState]",
        leFromInventory: c_enum8[enums.InventoryChoice],
        lFromIndex: c_arg_p[nmse.cGcInventoryIndex],
        leToInventory: c_enum8[enums.InventoryChoice],
        lToIndex: c_arg_p[nmse.cGcInventoryIndex],
        leMode: Annotated[enums.TryStoreMode, c_enum32[enums.TryStoreMode]],
        lErrorMessage: c_arg_p[basic.cTkFixedString0x20],
    ) -> Annotated[bool, c_bool]: ...

    @function_hook(
        "48 89 5C 24 ? 48 89 74 24 ? 57 48 83 EC ? 8B 05 ? ? ? ? 48 8B F1 85 C0 74 ? 83 F8 ? 0F 85 ? ? ? ? "
        "4C 8B 05"
    )
    def IsBlockedFromShipPurchase(self, this: "c_arg_p[cGcPlayerState]") -> Annotated[bool, c_bool]:
        """Determines whether the player is blocked from ship purchases or not. Active during certain
        expeditions. Modify the return value in an .after hook to enable / disable in game.
        """
        ...

    @function_hook("4C 8B DC 49 89 4B ? 53 48 81 EC ? ? ? ? 49 89 6B")
    def CanRepairTechnology(
        self,
        this: "c_arg_p[cGcPlayerState]",
        lItem: c_arg_p[nmse.cGcInventoryElement],
        leInventory: Annotated[enums.InventoryChoice, c_enum32[enums.InventoryChoice]],
        lbIsInstallation: Annotated[bool, c_bool],
    ) -> Annotated[bool, c_bool]:
        """Determines whether the player can repair the component corresponing to `lItem` in a maintenance
        screen. Modify the return value in an .after hook to enable / disable in game.

        Parameters
        ----------
        lItem
            A Pointer to cGcInventoryElement.
        """
        ...

    @function_hook(
        "8B 05 ? ? ? ? 85 C0 74 ? 83 F8 ? 75 ? 48 8B 05 ? ? ? ? 80 B8 ? ? ? ? ? 75 ? 80 B8 ? ? ? ? ? 75 ? 32 "
        "C0 C3 80 B8"
    )
    def CorvetteWorkshopBlockedBySeason(self, this: "c_arg_p[cGcPlayerState]") -> Annotated[bool, c_bool]: ...


class cGcPlayerRespawn(Structure):
    @function_hook("48 8B C4 89 50 ? 48 89 48 ? 55 53 56")
    def DoPlayerRespawn(
        self,
        this: "c_arg_p[cGcPlayerRespawn]",
        leReason: Annotated[enums.RespawnReason, c_enum32[enums.RespawnReason]],
        lbFirstCall: Annotated[bool, c_bool],
    ) -> None: ...


class cGcPlayerShipOwnership(PartialStruct):
    class sGcShipData(PartialStruct):
        _total_size_ = 0x30

        # Not sure about these...
        # Mapping is found in cGcPlayerShipOwnership::cGcPlayerShipOwnership but they don't seem to line up
        # with old data.
        mPlayerShipNode: Annotated[basic.TkHandle, 0x0]
        mpPlayerShipAttachment: Annotated[c_uint64, 0x8]  # cTkAttachmentPtr
        mPlayerShipSeed: Annotated[basic.cTkSeed, 0x10]  # TODO: Fix - Not sure if the seed is here any more?
        mfUnknown0x20: Annotated[float, Field(c_float, 0x20)]
        mbUnknown0x28: Annotated[bool, Field(c_bool, 0x28)]  # Looks like "is valid/data"

    class eMeshRefreshState(IntEnum):
        ReadyForRefresh = 0x0
        Generating = 0x1
        SwapMesh = 0x2

    @function_hook(
        "48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 41 54 41 56 41 57 48 83 EC ? 45 33 E4 48 C7 "
        "41"
    )
    def cGcPlayerShipOwnership(self, this: "c_arg_p[cGcPlayerShipOwnership]"): ...

    @function_hook(
        "48 89 5C 24 ? 48 89 74 24 ? 55 57 41 54 41 56 41 57 48 8D 6C 24 ? 48 81 EC ? ? ? ? 45 33 E4 48 8B "
        "F1 44 38 A1"
    )
    def UpdateMeshRefresh(self, this: "c_arg_p[cGcPlayerShipOwnership]"): ...

    @function_hook("48 8B C4 55 53 56 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 80 B9 ? ? ? ? ? 48 8B F1")
    def Update(
        self,
        this: "c_arg_p[cGcPlayerShipOwnership]",
        lfTimestep: Annotated[float, c_float],
    ): ...

    @function_hook("44 89 44 24 ? 55 53 56 57 41 54 41 55 41 57")
    def SpawnNewShip(
        self,
        this: "c_arg_p[cGcPlayerShipOwnership]",
        lMatrix: c_arg_p[basic.cTkMatrix34],
        leLandingGearState: c_uint32,  # cGcPlayerShipOwnership::ShipSpawnLandingGearState
        liShipIndex: c_int32,
        lbSpawnShipOverride: c_bool,
    ) -> Annotated[bool, c_bool]: ...

    @function_hook("40 55 53 57 41 54 41 55 41 56 48 8D 6C 24 ? 48 81 EC ? ? ? ? 48 8B 1D")
    def DestroyShip(
        self,
        this: "c_arg_p[cGcPlayerShipOwnership]",
        liShipIndex: c_int32,
    ) -> Annotated[bool, c_bool]: ...

    @function_hook("83 FA ? 75 ? 48 8B 05 ? ? ? ? 8B 90 ? ? ? ? 48 63 C2 48 8D 14 40 48 03 D2")
    def GetShipComponent(
        self,
        this: "c_arg_p[cGcPlayerState]",
        liShipIndex: Annotated[int, c_int32],
    ) -> Annotated[int, c_uint64]:  # cTkComponent *
        ...

    # Found in cGcPlayerShipOwnership::cGcPlayerShipOwnership
    mShips: Annotated[list[sGcShipData], Field(sGcShipData * 12, 0x60)]
    # Both these found at the top of cGcPlayerShipOwnership::UpdateMeshRefresh
    mbShouldRefreshMesh: Annotated[bool, Field(c_bool, 0xA9F0)]
    mMeshRefreshState: Annotated[c_enum32[eMeshRefreshState], 0xA9F4]
    mRefreshSwapRes: Annotated[cTkSmartResHandle, 0xA9F8]


class cGcPlayerVehicleOwnership(PartialStruct):
    # Found in cGcPlayerVehicleOwnership::cGcPlayerVehicleOwnership
    mbShouldRefreshMesh: Annotated[bool, Field(c_bool, 0x730)]

    @function_hook("48 89 5C 24 ? 57 48 83 EC ? 33 FF 48 C7 41 ? ? ? ? ? 48 89 79 ? 48 B8")
    def cGcPlayerVehicleOwnership(self, this: "c_arg_p[cGcPlayerVehicleOwnership]"): ...


class cGcPlayerCreatureOwnership(Structure):
    @function_hook(
        "48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 41 54 41 55 41 56 41 57 48 83 EC ? 4C 8B F1 48 8B D9"
    )
    def cGcPlayerCreatureOwnership(self, this: "c_arg_p[cGcPlayerCreatureOwnership]"): ...


class cGcPlayerMultitoolOwnership(Structure):
    @function_hook(
        "48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 41 56 41 57 48 83 EC ? 45 33 FF 0F 29 74 24 ? 44 89 39"
    )
    def cGcPlayerMultitoolOwnership(self, this: "c_arg_p[cGcPlayerMultitoolOwnership]"): ...


class cGcPlayerFreighterOwnership(PartialStruct):
    _total_size_ = 0x4C0
    # Found in cGcPlayerBasePersistentBuffer::LoadGalacticAddress
    mFreighterMatrix: Annotated[basic.cTkMatrix34, 0x3A0]

    @function_hook("48 89 5C 24 ? 48 89 74 24 ? 57 48 83 EC ? 0F 57 C0 48 8D 05")
    def cGcPlayerFreighterOwnership(self, this: "c_arg_p[cGcPlayerFreighterOwnership]"): ...

    @function_hook("48 89 5C 24 ? 48 89 74 24 ? 55 48 8D AC 24 ? ? ? ? 48 81 EC ? ? ? ? 48 8B D9 E8")
    def ResetPlayerFreighterBase(
        self, this: "c_arg_p[cGcPlayerFreighterOwnership]"
    ) -> Annotated[bool, c_bool]: ...


class cGcPlayerFleetManager(PartialStruct):
    _total_size_ = 0x3FB0

    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 48 83 EC ? 0F 57 C0 48 8D 05")
    def cGcPlayerFleetManager(self, this: "c_arg_p[cGcPlayerFleetManager]"): ...


class cGcGalacticVoxelCoordinate(PartialStruct):
    mX: Annotated[int, Field(c_int16, 0x0)]
    mZ: Annotated[int, Field(c_int16, 0x2)]
    mY: Annotated[int, Field(c_int16, 0x4)]
    mbValid: Annotated[bool, Field(c_bool, 0x6)]


class cGcGalacticSolarSystemAddress(PartialStruct):
    mVoxelCoordinate: Annotated[cGcGalacticVoxelCoordinate, 0x0]
    mSolarIndex: Annotated[int, Field(c_uint16, 0x8)]
    mIteration: Annotated[int, Field(c_uint16, 0xA)]


class SolarQueryResult(PartialStruct):
    mu64UA: Annotated[int, Field(c_uint64, 0x0)]
    mSolarSystemAddress: Annotated[cGcGalacticSolarSystemAddress, 0x8]
    mLocalPoint: Annotated[basic.cTkVector3, 0x20]
    mGlobalPoint: Annotated[basic.cTkVector3, 0x30]

    @static_function_hook(
        "48 89 6C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 41 54 41 56 41 57 48 83 EC ? 44 0F B7 41"
    )
    @staticmethod
    def ComputeLightyearDistanceBetweenSolarSystems(
        lFrom: "c_arg_p[SolarQueryResult]",
        lTo: "c_arg_p[SolarQueryResult]",
    ) -> Annotated[float, c_float]: ...


class sVisitedSystem(PartialStruct):
    mVoxel: Annotated[cGcGalacticVoxelCoordinate, 0x0]
    miSystemIndex: Annotated[int, Field(c_int16, 0x8)]
    # This value is actually storing the indexes of the planets.
    # So a value of 0b1101 would mean you have visited planets 0, 2 and 3 (by index).
    miPlanetsVisited: Annotated[int, Field(c_uint16, 0xA)]


class cGcVisitedSystemsBuffer(PartialStruct):
    mVisitedSystems: Annotated[tuple[sVisitedSystem, ...], Field(sVisitedSystem * 0x200, 0x0)]
    miCurrentPosition: Annotated[int, Field(c_int32, 0x1800)]
    miVisitedSystemsCount: Annotated[int, Field(c_int32, 0x1804)]

    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 41 54 41 55 41 56 41 57 48 83 EC ? 48 8B 2A")
    def VisitNewGalacticAddress(
        self,
        this: "c_arg_p[cGcVisitedSystemsBuffer]",
        lu64Address: c_arg_p[c_uint64],
    ): ...


class sHashValue(PartialStruct):
    muHashValue: Annotated[int, Field(c_uint16, 0x0)]
    miTimeStamp: Annotated[int, Field(c_int16, 0x2)]


class cGcNetworkBufferHash(PartialStruct):
    _total_size_ = 0x30
    # cGcNetworkBufferHash_vtbl *__vftable
    kiChunkSize: Annotated[int, Field(c_int32, 0x8)]
    miChunkHashOffset: Annotated[int, Field(c_int32, 0xC)]
    maChunkHashValues: Annotated[basic.TkStd.tk_vector[sHashValue], 0x10]
    mu64Timestamp: Annotated[int, Field(c_uint64, 0x20)]
    mbInitialised: Annotated[bool, Field(c_bool, 0x28)]


class cGcNetworkSynchronisedBuffer(PartialStruct):
    pass


class cGcBaseBuildingBaseLayout(PartialStruct):
    mBaseUA: Annotated[int, Field(c_uint64, 0x0)]
    mBasePosition: Annotated[basic.cTkVector3, 0x10]
    mfBaseRadiusSqr: Annotated[float, Field(c_float, 0x130)]


class cGcPlayerBasePersistentBuffer(cGcNetworkSynchronisedBuffer):
    class PlayerBasePersistentData(PartialStruct):
        _total_size_ = 0xD0
        mData: Annotated[nmse.cGcPersistentBaseEntry, 0x10]
        mpBuildingEntry: Annotated[_Pointer[nmse.cGcBaseBuildingEntry], 0xC0]

    # Found in cGcPlayerBasePersistentBuffer::LoadGalacticAddress
    # Some also just found in memory (offsets seem 0x10 less than 4.13 up to a point.)
    maBaseBuildingObjects: Annotated[basic.TkStd.tk_vector[PlayerBasePersistentData], 0x30]
    muCurrentAddress: Annotated[int, Field(c_uint64, 0x40)]
    muiLastUpdateTimestamp: Annotated[int, Field(c_uint64, 0x48)]
    mBaseMatrix: Annotated[basic.cTkPhysRelMat34, 0x50]
    muBaseUA: Annotated[int, Field(c_uint64, 0x40)]
    mOwner: Annotated[nmse.cGcDiscoveryOwner, 0xF0]
    mName: Annotated[basic.cTkFixedString0x40, 0x1F4]
    meBaseType: Annotated[c_enum32[enums.cGcPersistentBaseTypes], 0x23C]
    mpLayoutHandle: Annotated[_Pointer[cGcBaseBuildingBaseLayout], 0x308]
    # Found in cGcPersistentInteractionsManager::PopulateArrays
    muiValidObjectsCount: Annotated[int, Field(c_uint32, 0x310)]
    mbIsReported: Annotated[bool, Field(c_bool, 0x371)]

    @function_hook("48 8B C4 53 48 81 EC ? ? ? ? 48 89 68 ? 48 8B D9 48 8B 69")
    def LoadGalacticAddress(
        self,
        this: "c_arg_p[cGcPlayerBasePersistentBuffer]",
        lu64Address: c_arg_p[c_uint64],
        luiThisIndex: c_arg_p[c_uint64],
    ): ...


class cGcPersistentInteractionBuffer(cGcNetworkSynchronisedBuffer):
    # _total_size_ = 0x190
    # Found in cGcPersistentInteractionBuffer::SaveInteraction
    miLastBufferIndex: Annotated[int, Field(c_int32, 0x30)]
    muCurrentAddress: Annotated[int, Field(c_uint64, 0x38)]
    meType: Annotated[c_enum32[enums.cGcInteractionBufferType], 0x40]
    maBufferData: Annotated[basic.cTkDynamicArray[nmse.cGcInteractionData], 0x50]

    @function_hook("40 53 56 57 41 56 48 81 EC ? ? ? ? 48 8B F1")
    def LoadGalacticAddressBuffers(
        self,
        this: "c_arg_p[cGcPersistentInteractionBuffer]",
        lu64Address: c_arg_p[c_uint64],
    ): ...

    @function_hook("48 89 5C 24 ? 57 48 83 EC ? 48 8B FA 48 8B D9 8B 51 ? 48 8B CF")
    def PopulateBufferData(
        self,
        this: "c_arg_p[cGcPersistentInteractionBuffer]",
        lBufferData: c_arg_p[nmse.cGcInteractionBuffer],
    ): ...

    @function_hook("48 89 5C 24 ? 57 48 83 EC ? 0F 10 1A 41 0F B6 D9")
    def SaveInteraction(
        self,
        this: "c_arg_p[cGcPersistentInteractionBuffer]",
        lPosition: c_arg_p[basic.cTkVector3],
        lData: c_arg_p[nmse.cGcInteractionData],
        lbReplace: Annotated[bool, c_bool],
        lfRadius: Annotated[float, c_float],
    ): ...


class cGcPersistentInteractionsManager(PartialStruct):
    # Found in cGcPersistentInteractionsManager::LoadGalacticAddressBuffers
    maPersistentBaseBuffers: Annotated[basic.TkStd.tk_vector[_Pointer[cGcPlayerBasePersistentBuffer]], 0x2408]
    mDistressSignalBuffer: Annotated[cGcPersistentInteractionBuffer, 0x2420]
    mCrateBuffer: Annotated[cGcPersistentInteractionBuffer, 0x25B0]
    mDestructableBuffer: Annotated[cGcPersistentInteractionBuffer, 0x2740]
    mCostBuffer: Annotated[cGcPersistentInteractionBuffer, 0x28D0]
    mBuildingBuffer: Annotated[cGcPersistentInteractionBuffer, 0x2A60]
    mCreatureBuffer: Annotated[cGcPersistentInteractionBuffer, 0x2BF0]
    mPersonalBuffer: Annotated[cGcPersistentInteractionBuffer, 0x2D80]
    mFireteamSyncBuffer: Annotated[cGcPersistentInteractionBuffer, 0x2F10]
    mVisitedSystemsBuffer: Annotated[cGcVisitedSystemsBuffer, 0x1A5270]

    @function_hook("48 89 5C 24 ? 55 56 57 41 54 41 55 41 56 41 57 48 83 EC ? 4C 8B E9 4C 8B FA")
    def LoadGalacticAddressBuffers(
        self,
        this: "c_arg_p[cGcPersistentInteractionsManager]",
        lu64Address: c_arg_p[c_uint64],
    ): ...

    @function_hook("48 8B C4 4C 89 40 ? 55 53 41 55 41 57")
    def PopulateArrays(
        self,
        this: "c_arg_p[cGcPersistentInteractionsManager]",
        lArrayData: c_arg_p[nmse.cGcInteractionBuffer * 0xB],
        lPlayerBaseArrayData: c_arg_p[basic.cTkDynamicArray[nmse.cGcPersistentBase]],
        lMaintenanceData: c_arg_p[basic.cTkDynamicArray[nmse.cGcMaintenanceContainer]],
        lVisitedSystems: c_arg_p[basic.cTkDynamicArray[c_uint64]],
    ): ...


class cGcPlayerSquadronOwnership(PartialStruct):
    mRNG: Annotated[cTkPersonalRNG, 0x4]


class WarpCapabilityResult(PartialStruct):
    pass


class cGcGalaxyVoxelAttributesData(nmse.cGcGalaxyVoxelAttributesData):
    @function_hook("33 C0 0F 57 C0 0F 11 01 0F 11 41 ? 0F 11 41 ? 48 89 41 ? 48 89 41 ? 48 89 41 ? 48 89 41")
    def SetDefaults(self, this: "c_arg_p[cGcGalaxyVoxelAttributesData]"): ...


class cGcGalaxyStarAttributesData(nmse.cGcGalaxyStarAttributesData):
    @function_hook(
        "48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 41 56 48 83 EC ? 48 8B D9 48 8D 41"
    )
    def SetDefaults(self, this: "c_arg_p[cGcGalaxyStarAttributesData]"): ...


class cTkParallelRNG(PartialStruct):
    _k: Annotated[tuple[int, ...], Field(c_uint64 * 4, 0x0)]
    _s: Annotated[tuple[int, ...], Field(c_uint64 * 4, 0x20)]
    _o: Annotated[tuple[int, ...], Field(c_uint64 * 4, 0x40)]
    _o_counter: Annotated[int, Field(c_uint16, 0x60)]


class cGcGalaxyVoxelData(Structure): ...


class cGcGalaxyVoxelGenerator(nmse.cGcGalaxyStarAttributesData):
    @static_function_hook("48 8B C4 48 89 48 ? 55 53 57 41 55 41 57")
    @staticmethod
    def Populate(
        lu64UniverseAddress: Annotated[int, c_uint64],
        lVoxelData: c_arg_p[cGcGalaxyVoxelData],
        lRootOffset: c_arg_p[basic.Vector3f],
    ): ...


class cGcGalaxyAttributeGenerator(Structure):
    class StarSystemKeyAttributes(PartialStruct):
        _total_size_ = 0x30
        # These can all be found in cGcGalaxyAttributeGenerator::ClassifyStarKeyAttributes
        meTradingClass: Annotated[
            c_enum32[enums.cGcTradingClass],
            Field(c_enum32[enums.cGcTradingClass], 0x0),
        ]
        meWealthClass: Annotated[c_enum32[enums.cGcWealthClass], Field(c_enum32[enums.cGcWealthClass], 0x4)]
        meConflictLevel: Annotated[
            c_enum32[enums.cGcPlayerConflictData],
            Field(c_enum32[enums.cGcPlayerConflictData], 0x8),
        ]
        meRace: Annotated[c_enum32[enums.cGcAlienRace], Field(c_enum32[enums.cGcAlienRace], 0xC)]
        meType: Annotated[c_enum32[enums.cGcGalaxyStarTypes], Field(c_enum32[enums.cGcGalaxyStarTypes], 0x10)]
        # cGcGalaxyAttributeGenerator::StarSystemKeyAttributes::Tag
        meTag: Annotated[int, Field(c_int32, 0x14)]
        meAnomaly: Annotated[int, Field(c_uint32, 0x18)]  # Actually _BYTE[4]
        muPlanetCount: Annotated[int, Field(c_uint32, 0x1C)]
        muSafeStartPlanet: Annotated[int, Field(c_uint32, 0x20)]
        mbAbandonedSystem: Annotated[bool, Field(c_bool, 0x24)]
        mbIsPirateSystem: Annotated[bool, Field(c_bool, 0x25)]
        muPrimePlanetCount: Annotated[int, Field(c_uint32, 0x28)]
        mbUnknown0x2C: Annotated[bool, Field(c_bool, 0x2C)]
        mbUnknown0x2D: Annotated[bool, Field(c_bool, 0x2D)]

    @static_function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 48 83 EC ? 0F BF 41")
    @staticmethod
    def ClassifyVoxel(
        lCoordinate: c_arg_p[cGcGalacticVoxelCoordinate],
        lOutput: c_arg_p[cGcGalaxyVoxelAttributesData],
    ): ...

    @static_function_hook("48 89 54 24 ? 55 53 56 57 41 54 41 55 41 56 48 8B EC")
    @staticmethod
    def ClassifyStarSystem(lUA: c_uint64, lOutput: c_arg_p[cGcGalaxyStarAttributesData]): ...

    @static_function_hook(
        "48 89 5C 24 ? 48 89 74 24 ? 55 57 41 54 41 56 41 57 48 8D 6C 24 ? 48 81 EC ? ? ? ? 8B F9"
    )
    @staticmethod
    def ClassifyStarKeyAttributes_Prep(lUA: c_uint64, lKeyAttributes: c_arg_p[StarSystemKeyAttributes]):
        # Prep function for the below one.
        pass

    @static_function_hook("48 89 5C 24 ? 66 89 54 24")
    @staticmethod
    def ClassifyStarKeyAttributes(
        lIndexPrimedPRNG: c_arg_p[cTkParallelRNG],
        liSolarIndexInVoxel: Annotated[int, c_uint16],
        lVoxelAttributes: c_arg_p[cGcGalaxyVoxelAttributesData],
        lKeyAttributes: c_arg_p[StarSystemKeyAttributes],
        lUA: Annotated[int, c_uint64],
    ):
        pass


class cGcDiscoveryData(PartialStruct):
    mUniverseAddress: Annotated[int, Field(c_uint64, 0x0)]
    meType: Annotated[c_enum32[enums.cGcDiscoveryType], 0x40]


class cGcDiscoveryManager(PartialStruct):
    @function_hook(
        "48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 41 56 48 83 EC ? 48 8D 79 ? 48 8B D9"
    )
    def SubmitDiscoveryData(
        self,
        this: "c_arg_p[cGcDiscoveryManager]",
        lDiscoveryData: c_arg_p[cGcDiscoveryData],
        lpbLocallyNew: c_arg_p[c_bool],
    ): ...


class cGcGameState(PartialStruct):
    # Found in cGcGameState::cGcGameState
    mPlayerState: Annotated[cGcPlayerState, 0xAAD0]
    mSavedSpawnState: Annotated[nmse.cGcPlayerSpawnStateData, 0xD5080]
    mPlayerShipOwnership: Annotated[cGcPlayerShipOwnership, 0xD5160]
    mPlayerVehicleOwnership: Annotated[cGcPlayerVehicleOwnership, 0xDFB80]
    mPlayerCreatureOwnership: Annotated[cGcPlayerCreatureOwnership, 0xE02D0]
    mPlayerMultitoolOwnership: Annotated[cGcPlayerMultitoolOwnership, 0x2B21D0]
    mPlayerFreighterOwnership: Annotated[
        tuple[cGcPlayerFreighterOwnership, ...],
        Field(cGcPlayerFreighterOwnership * 4, 0x2B8350),
    ]
    mPlayerFleetManager: Annotated[
        tuple[cGcPlayerFleetManager, ...],
        Field(cGcPlayerFleetManager * 4, 0x2B9650),
    ]
    mPlayerSquadronOwnership: Annotated[cGcPlayerSquadronOwnership, 0x2C9550]
    # mDiscoveryManager: Annotated[cGcDiscoveryManager, 0x2BA3B8]
    # Found passed into cGcPersistentInteractionsManager::LoadGalacticAddressBuffers wherever it is called.
    # Need to subtract the offset of cGcGamestate from the address in the exe which is the pointer to the
    # start of cGcApplication::Data
    mSavedInteractionsManager: Annotated[cGcPersistentInteractionsManager, 0x317C00]

    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 41 56 48 83 EC ? C7 41")
    def cGcGameState(self, this: "c_arg_p[cGcGameState]"): ...

    @function_hook(
        "48 89 5C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 55 41 54 41 55 41 56 41 57 48 8D AC 24 ? ? ? ? 48 81 EC ? "
        "? ? ? 48 8B 99"
    )
    def OnSaveProgressCompleted(
        self,
        this: "c_arg_p[cGcGameState]",
        a2: c_uint64,
        lbShowMessage: Annotated[bool, c_bool],
        lbFullSave: Annotated[bool, c_bool],
        leSaveReason: c_int32,
    ): ...

    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 48 83 EC ? 48 8B DA 33 ED 48 8B CB")
    def LoadFromPersistentStorage(
        self,
        this: "c_arg_p[cGcGameState]",
        leSlot: Annotated[int, c_uint32],
        a3: c_int32,
        lbNetworkClientLoad: Annotated[bool, c_bool],
    ) -> Annotated[int, c_uint64]: ...

    @function_hook(
        "48 8B C4 48 89 58 ? 48 89 70 ? 48 89 78 ? 55 41 54 41 55 41 56 41 57 48 8D A8 ? ? ? ? 48 81 EC ? ? "
        "? ? F3 0F 10 91"
    )
    def Update(self, this: "c_arg_p[cGcGameState]", lfTimeStep: Annotated[float, c_float]): ...

    @function_hook("40 53 56 41 54 41 55 41 56")
    def ComputeWarpCapability(
        self,
        this: "c_arg_p[cGcGameState]",
        result: c_arg_p[WarpCapabilityResult],
        lfLightyearDistance: Annotated[float, c_float],
        lbIsCenter: Annotated[bool, c_bool],
        lJumpTargetPackedUA: Annotated[int, c_uint64],
        lStarData: c_arg_p[cGcGalaxyAttributeGenerator.StarSystemKeyAttributes],
    ) -> Annotated[int, c_uint64]:  # WarpCapabilityResult *
        ...


class cTkFSM(Structure):
    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 48 83 EC ? 33 ED 48 89 51")
    def Construct(
        self,
        this: "c_arg_p[cTkFSM]",
        lpOffsetTable: c_uint64,
        lInitialState: c_uint64,
    ): ...

    @function_hook("48 89 5C 24 ? 57 48 83 EC ? 48 8B 05 ? ? ? ? 48 8B D9 0F 29 74 24")
    def Update(self, this: "c_arg_p[cTkFSM]"):
        """Run every frame. Depsite `this` being of type `cTkFSM`, it's actually a pointer to the
        `cGcApplication` singleton since it has `cTkFSM` as a subclass."""
        ...

    @function_hook("48 89 6C 24 ? 48 89 74 24 ? 57 48 83 EC ? 4C 8B 51 ? 49 8B E8")
    def StateChange(
        self,
        this: "c_arg_p[cTkFSM]",
        lNewStateID: c_uint64,
        lpUserData: c_uint64,
        lbForceRestart: Annotated[bool, c_bool],
    ): ...


class cTkHavokCharacterController(PartialStruct):
    mTargetVelocity: Annotated[basic.cTkVector3, 0xE0]


class cGcPlayerController(Structure): ...


class cGcPlayerCommunicator(PartialStruct):
    # Found in cGcPlayerCommunicator::Update passed into cGcInteractionComponent::FindFirstTypedComponent
    mActiveNode: Annotated[basic.TkHandle, 0x78]

    @function_hook("F3 0F 11 4C 24 ? 4C 8B DC 55 56 49 8D AB")
    def Update(
        self,
        this: "c_arg_p[cGcPlayerCommunicator]",
        lfTimeStep: Annotated[float, c_float],
    ): ...


class cGcPlayer(PartialStruct):
    mRootNode: Annotated[basic.TkHandle, 0xE0]
    mPhysicsController: Annotated[_Pointer[cTkHavokCharacterController], 0x160]
    mGraphicsMatrix: Annotated[basic.cTkPhysRelMat34, 0x310]
    mPosition: Annotated[basic.cTkVector3, 0x360]
    mEquipmentNode: Annotated[basic.TkHandle, 0x380]
    mAudioObject: Annotated[TkAudioObject, 0x3D0]
    # Found in cGcPlayer::Prepare around where the number 0xFA83126E / -92073362 is
    mbSpawned: Annotated[bool, Field(c_bool, 0x3160)]
    mbIsRunning: Annotated[bool, Field(c_bool, 0x3162)]
    mbIsAutoWalking: Annotated[bool, Field(c_bool, 0x3168)]
    mFacingDir: Annotated[basic.cTkVector3, 0x3480]
    mfPitch: Annotated[float, Field(c_float, 0x3494)]
    mfJetpackTank: Annotated[float, Field(c_float, 0x3524)]
    mfJetpackUpForce: Annotated[float, Field(c_float, 0x3524)]
    mfJetpackForce: Annotated[float, Field(c_float, 0x3530)]
    mfJetpackIgnitionForce: Annotated[float, Field(c_float, 0x3534)]
    # Found Above the cGcPlayer::UpdateGraphics call in cGcPlayer::CheckFallenThroughFloor
    mfAirTimer: Annotated[float, Field(c_float, 0x3560)]
    mfStamina: Annotated[float, Field(c_float, 0x56A0)]
    mbIsTransitioning: Annotated[bool, Field(c_bool, 0x56A8)]
    mbIsDying: Annotated[bool, Field(c_bool, 0x5780)]
    mbTorchActive: Annotated[bool, Field(c_bool, 0x5828)]
    mbTorchLightNeeded: Annotated[bool, Field(c_bool, 0x582A)]
    mCommunicator: Annotated[cGcPlayerCommunicator, 0x5960]

    @function_hook("40 55 41 54 48 8D AC 24 ? ? ? ? 48 81 EC ? ? ? ? 48 8B 05")
    def CheckFallenThroughFloor(self, this: "c_arg_p[cGcPlayer]"): ...

    @function_hook("48 8B C4 4C 89 48 ? 44 89 40 ? 55 53 56")
    def TakeDamage(
        self,
        this: "c_arg_p[cGcPlayer]",
        lfDamageAmount: Annotated[float, c_float],
        leDamageType: Annotated[enums.cGcDamageType, c_enum32[enums.cGcDamageType]],
        lDamageId: c_arg_p[basic.TkID0x10],
        lDir: c_arg_p[basic.Vector3f],
        lpOwner: c_uint64,  # cGcOwnerConcept *
        laEffectsDamageMultipliers: c_uint64,  # std::vector<cGcCombatEffectDamageMultiplier,TkSTLAllocatorShim<cGcCombatEffectDamageMultiplier,4,-1> > *  # noqa
    ): ...

    @function_hook("40 53 48 81 EC E0 00 00 00 48 8B D9 E8 ?? ?? ?? ?? 83 78 10 05")
    def OnEnteredCockpit(self, this: "c_arg_p[cGcPlayer]"): ...

    @function_hook("40 53 48 83 EC 20 48 8B 1D ?? ?? ?? ?? E8 ?? ?? ?? ?? 83 78 10 05 75 ?? 48 8B")
    def GetDominantHand(self, this: "c_arg_p[cGcPlayer]") -> Annotated[int, c_int64]: ...

    @function_hook("48 8B C4 F3 0F 11 48 10 55 53 56 57 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 44 0F 29 A0")
    def Update(self, this: "c_arg_p[cGcPlayer]", lfStep: Annotated[float, c_float]): ...

    @function_hook("48 8B C4 48 89 58 ? 48 89 70 ? 57 48 81 EC ? ? ? ? 0F 29 70 ? 0F B6 F2")
    def UpdateGraphics(self, this: "c_arg_p[cGcPlayer]", lbSetNode: Annotated[bool, c_bool]): ...

    @function_hook("48 8B C4 55 53 56 57 41 54 41 56 41 57 48 8D 6C 24")
    def Prepare(self, this: "c_arg_p[cGcPlayer]", lpController: c_arg_p[cGcPlayerController]): ...

    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 48 83 EC ? 48 8B FA 48 8B D9 48 8B 15")
    def SetToPosition(
        self,
        this: "c_arg_p[cGcPlayer]",
        lPos: c_arg_p[basic.cTkBigPos],
        lDir: c_arg_p[basic.cTkVector3],
        lVel: c_arg_p[basic.cTkVector3],
    ): ...

    @function_hook("48 89 4C 24 ? 55 41 55 48 8D AC 24 ? ? ? ? 48 81 EC ? ? ? ? 45 33 ED")
    def RenderInventoryEditor(self, this: "c_arg_p[cGcPlayer]"): ...

    @function_hook("48 8B C4 55 41 54 41 55 48 8D A8")
    def RenderNGui(self, this: "c_arg_p[cGcPlayer]"): ...

    @function_hook(
        "48 8B 91 ? ? ? ? 48 85 D2 74 ? 48 8B CA 4C 8D 15 ? ? ? ? 48 C1 F9 ? 45 33 C0 81 F9 ? ? ? ? 77 ? 48 "
        "63 C1 4C 6B C8 ? 4B 8D 04 11 4B 39 54 11 ? 74 ? 49 8B C0 48 85 C0 74 ? 81 F9 ? ? ? ? 77 ? 48 63 C1 "
        "48 6B C8 ? 4A 39 54 11 ? 75 ? 4E 8D 04 11 0F BF 0D ? ? ? ? 49 8B D0 E9 ? ? ? ? 33 C0 C3 CC CC CC CC "
        "CC 48 8B 05"
    )
    def GetSpaceship(self, this: "c_arg_p[cGcPlayer]"): ...

    @function_hook("48 8B C4 48 89 58 ? 57 48 81 EC ? ? ? ? 0F 10 81")
    def SetFacing(self, this: "c_arg_p[cGcPlayer]", lDir: c_arg_p[basic.cTkVector3]): ...

    @function_hook("40 55 53 56 57 41 54 41 55 48 8D AC 24")
    def UpdateAction(self, this: "c_arg_p[cGcPlayer]", lfStep: Annotated[float, c_float]): ...

    @function_hook("40 57 48 81 EC ? ? ? ? 48 8B 05 ? ? ? ? 48 8B F9")
    def ResetInSpaceStation(self, this: "c_arg_p[cGcPlayer]") -> None:
        """Fades the screen out and sets the player position to the space station spawn point,
        displaying an OSD message.

        """
        ...


class cGcPlanetGenerationInputData(nmse.cGcPlanetGenerationInputData):
    @function_hook(
        "40 53 48 83 EC ? 0F 57 C0 48 C7 44 24 ? ? ? ? ? 0F 11 01 48 8B D9 C6 44 24 ? ? 0F 11 41 ? 0F 10 44 "
        "24 ? 0F 11 41 ? 48 83 C1 ? E8 ? ? ? ? 48 8D 4B ? E8 ? ? ? ? 48 8D 4B ? E8 ? ? ? ? 48 8D 4B"
    )
    def SetDefaults(self, this: "c_arg_p[cGcPlanetGenerationInputData]"): ...


class cGcTerrainRegionMap(PartialStruct):
    mfCachedRadius: Annotated[float, Field(c_float, 0x30)]
    mMatrix: Annotated[basic.cTkMatrix34, 0xD3490]
    mRootNode: Annotated[basic.TkHandle, 0x9E808]

    @function_hook("48 89 5C 24 ? 48 89 74 24 ? 57 48 83 EC ? 0F 29 74 24 ? 48 8D 05")
    def cGcTerrainRegionMap(self, this: "c_arg_p[cGcTerrainRegionMap]"): ...

    @function_hook(
        "48 8B C4 48 89 48 ? 55 53 56 57 41 54 41 55 41 56 41 57 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 0F 29 70 "
        "? 48 8D B1"
    )
    def Construct(
        self,
        this: "c_arg_p[cGcTerrainRegionMap]",
        lRootNode: basic.TkHandle,
        lpGeneratorData: c_uint64,  # cTkVoxelGeneratorData*
        lpBuildingData: c_uint64,  # cGcPlanetBuildingData*
        liRadius: c_int32,
        liBorderRegions: c_int32,
    ): ...


class cGcPlanet(PartialStruct):
    # This is found in cGcSolarSystem::cGcSolarSystem near the call to cGcPlanet::cGcPlanet
    _total_size_ = 0xD9170
    # Most of these found in cGcPlanet::Construct or cGcPlanet::cGcPlanet
    mPlanetDiscoveryData: Annotated[cGcDiscoveryData, 0x8]
    miPlanetIndex: Annotated[int, Field(c_int32, 0x50)]
    mPlanetData: Annotated[nmse.cGcPlanetData, 0x60]
    mPlanetGenerationInputData: Annotated[cGcPlanetGenerationInputData, 0x3B40]
    # Passed in to cGcTerrainRegionMap::cGcTerrainRegionMap
    mRegionMap: Annotated[cGcTerrainRegionMap, 0x3C70]
    # Found directly below that. One of these I think is wrong/gone.
    mRegionNode: Annotated[basic.TkHandle, 0xD74B0]
    mNode: Annotated[basic.TkHandle, 0xD74B8]
    mPlanetMeshNode: Annotated[basic.TkHandle, 0xD74BC]
    mAtmosphereNode: Annotated[basic.TkHandle, 0xD74C0]
    mRingNode: Annotated[basic.TkHandle, 0xD74C4]

    mPosition: Annotated[basic.Vector3f, 0xD74D0]
    mPlanetSceneNode: Annotated[basic.TkHandle, 0xD90AC]

    mpEnvProperties: Annotated[_Pointer[nmse.cGcEnvironmentProperties], 0xD9158]
    mpSkyProperties: Annotated[_Pointer[nmse.cGcPlanetSkyProperties], 0xD9160]

    @function_hook(
        "48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 41 56 48 83 EC ? 45 33 F6 48 C7 41 ? ? ? ? "
        "? 44 89 71 ? 48 8D 59"
    )
    def cGcPlanet(self, this: "c_arg_p[cGcPlanet]"): ...

    @function_hook("48 8B C4 48 89 58 ? 88 50 ? 55")
    def Generate(
        self,
        this: "c_arg_p[cGcPlanet]",
        lbLoad: Annotated[bool, c_bool],
        lPosition: c_arg_p[basic.Vector3f],
        lSolarSystemDiscoveryData: c_arg_p[cGcDiscoveryData],
        lGenerationInputParams: c_arg_p[nmse.cGcPlanetGenerationInputData],
    ): ...

    @function_hook("48 89 5C 24 ? 48 89 74 24 ? 57 48 83 EC ? 33 F6 89 51 ? 89 B1")
    def Construct(self, this: "c_arg_p[cGcPlanet]", liIndex: c_int32): ...

    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 56 57 41 56 48 83 EC ? 48 8B D9 8B 89")
    def SetupRegionMap(self, this: "c_arg_p[cGcPlanet]"): ...

    @function_hook("48 8B C4 53 57 48 81 EC ? ? ? ? F3 0F 10 15")
    def UpdateClouds(self, this: "c_arg_p[cGcPlanet]", lfTimeStep: Annotated[float, c_float]): ...

    @function_hook("40 53 48 83 EC ? 83 B9 ? ? ? ? ? 48 8B D9 0F 29 74 24 ? 75")
    def UpdateGravity(
        self,
        this: "c_arg_p[cGcPlanet]",
        lfNewGravityMultiplier: Annotated[float, c_float],
    ): ...

    @function_hook("40 55 57 48 8D AC 24 ? ? ? ? 48 81 EC ? ? ? ? 80 3D")
    def UpdateWeather(self, this: "c_arg_p[cGcPlanet]", lfTimeStep: Annotated[float, c_float]): ...

    @function_hook(
        "48 89 5C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 55 41 54 41 55 41 56 41 57 48 8D AC 24 ? ? ? ? 48 81 EC ? "
        "? ? ? 65 48 8B 04 25 ? ? ? ? 48 8B F9"
    )
    def PollToPrepare(self, this: "c_arg_p[cGcPlanet]"): ...


class cGcGalaxyAttributesAtAddress(PartialStruct):
    # Looks the same as 4.13
    # Looks to have changed as of 7.0
    mVoxel: Annotated[cGcGalaxyVoxelAttributesData, 0x0]
    mVoxelPrimaryColour: Annotated[basic.Colour, 0x90]
    mVoxelSecondaryColour: Annotated[basic.Colour, 0x90]
    mStar: Annotated[cGcGalaxyStarAttributesData, 0xB0]
    mbValid: Annotated[bool, Field(c_bool, 0x258)]

    @function_hook("48 89 5C 24 ? 57 48 83 EC ? 44 8B C2 C6 44 24")
    def Classify(self, this: "c_arg_p[cGcGalaxyAttributesAtAddress]", lUA: c_uint64): ...


class cGcSolarSystemGeometry(Structure): ...


class cGcSolarSystemGenerator(PartialStruct):
    mRNG: Annotated[cTkPersonalRNG, 0x510]

    class GenerationData(PartialStruct):
        _mpSolarSystem: Annotated[int, Field(c_uint64, 0x0)]
        mMetaData: Annotated[_Pointer[nmse.cGcSolarSystemData], 0x8]

        @property
        def mpSolarSystem(self):
            return cGcSolarSystem.from_address(self._mpSolarSystem)

    @function_hook(
        "48 89 5C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 55 41 54 41 55 41 56 41 57 48 8D AC 24 ? ? ? ? B8 ? ? ? ? "
        "E8 ? ? ? ? 48 2B E0 33 F6 0F 29 B4 24"
    )
    def GenerateQueryInfo(
        self,
        this: "c_arg_p[cGcSolarSystemGenerator]",
        lSeed: c_arg_p[basic.cTkSeed],
        lAttributes: c_arg_p[cGcGalaxyAttributesAtAddress],
        lData: "c_arg_p[cGcSolarSystemGenerator.GenerationData]",
    ): ...

    @function_hook(
        "48 8B C4 4C 89 48 ? 4C 89 40 ? 48 89 50 ? 48 89 48 ? 55 53 56 57 41 54 41 55 41 56 41 57 48 8D A8 ? "
        "? ? ? 48 81 EC ? ? ? ? 44 0F 29 B8"
    )
    def GeneratePlanetPositions(
        self,
        this: "c_arg_p[cGcSolarSystemGenerator]",
        lAttributes: c_arg_p[cGcGalaxyAttributesAtAddress],
        lData: "c_arg_p[cGcSolarSystemGenerator.GenerationData]",
        lpGeometry: c_arg_p[cGcSolarSystemGeometry],
    ): ...

    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 48 83 EC ? 48 8B FA 49 8B D9")
    def GenerateBasics(
        self,
        this: "c_arg_p[cGcSolarSystemGenerator]",
        lSeed: c_arg_p[basic.cTkSeed],
        lAttributes: c_arg_p[cGcGalaxyAttributesAtAddress],
        lStarKeyAttributes: c_arg_p[cGcGalaxyAttributeGenerator.StarSystemKeyAttributes],
        lData: "c_arg_p[cGcSolarSystemGenerator.GenerationData]",
    ): ...

    @function_hook(
        "48 8B C4 4C 89 48 ? 4C 89 40 ? 48 89 50 ? 48 89 48 ? 53 55 56 57 41 54 41 55 41 56 41 57 48 81 EC ? "
        "? ? ? 4C 63 9A"
    )
    def GeneratePlanetBiomes(
        self,
        this: "c_arg_p[cGcSolarSystemGenerator]",
        lAttributes: c_arg_p[cGcGalaxyAttributesAtAddress],
        lData: "c_arg_p[cGcSolarSystemGenerator.GenerationData]",
        lStarKeyAttributes: c_arg_p[cGcGalaxyAttributeGenerator.StarSystemKeyAttributes],
    ): ...


class cGcSpacePoiSiteComponent(PartialStruct):
    # All found by looking at memory and comparing to cGcSpacePoiSiteComponent::Prepare
    mPosition: Annotated[basic.cTkVector3, 0x40]
    mSpacePoiID: Annotated[basic.TkID0x10, 0x50]
    mpSpacePoiDataItem: Annotated[_Pointer[nmse.cGcSpacePoiTableItem], 0x80]
    mPosition2: Annotated[basic.cTkVector3, 0xF0]
    mDistanceFromCenter: Annotated[float, Field(c_float, 0x100)]
    mNode: Annotated[basic.TkHandle, 0x114]
    mRootNode: Annotated[basic.TkHandle, 0x118]
    mName: Annotated[basic.cTkFixedString0x80, 0x140]
    mDescription: Annotated[basic.cTkFixedString0x80, 0x1C0]

    @function_hook("48 89 5C 24 ? 48 89 74 24 ? 55 57 41 56 48 8D AC 24 ? ? ? ? 48 81 EC ? ? ? ? 48 63 FA")
    def GeneratePoiDescription(
        self,
        this: "c_arg_p[cGcSpacePoiSiteComponent]",
        lPoiType: Annotated[enums.cGcSpacePoiType, c_enum32[enums.cGcSpacePoiType]],
        a3: c_arg_p[cGcGalaxyAttributeGenerator],
    ) -> Annotated[int, c_uint64]: ...

    @function_hook(
        "48 89 5C 24 ? 48 89 74 24 ? 55 57 41 54 41 56 41 57 48 8D 6C 24 ? 48 81 EC ? ? ? ? 48 8B 51 ? 48 8B "
        "D9"
    )
    def Prepare(self, this: "c_arg_p[cGcSpacePoiSiteComponent]"): ...

    @function_hook("40 53 48 81 EC ? ? ? ? 48 8B 81 ? ? ? ? 48 8B D9 8B 88")
    def OnActivate(self, this: "c_arg_p[cGcSpacePoiSiteComponent]") -> Annotated[int, c_uint64]: ...

    @function_hook("48 89 5C 24 ? 57 48 83 EC ? 0F 29 74 24 ? 41 0F B6 F8 0F 28 F1 48 8B D9 E8 ? ? ? ? 80 BB")
    def AdvanceLifecycle(
        self,
        this: "c_arg_p[cGcSpacePoiSiteComponent]",
        lfTimeStep: Annotated[float, c_float],
        a3: Annotated[bool, c_bool],
    ): ...

    @function_hook("40 53 48 83 EC ? 48 8B 81 ? ? ? ? 48 8B D9 48 85 C0 0F 84 ? ? ? ? 83 B8 ? ? ? ? ? 0F 85")
    def UpdateSunTrackedPosition(self, this: "c_arg_p[cGcSpacePoiSiteComponent]"): ...


class cGcSolarSystemMapMarker(PartialStruct):
    pass


class cGcSolarSystemMapObject(PartialStruct):
    _total_size_ = 0xD0
    meType: Annotated[c_enum32[enums.cGcSolarSystemMapObjectType], 0x0]
    miIndex: Annotated[int, Field(c_int32, 0x8)]  # Planet index when the type is Planet or GasGiant.
    mVector: Annotated[basic.cTkVector3, 0x70]
    mNode: Annotated[basic.TkHandle, 0x80]
    mNode2: Annotated[basic.TkHandle, 0x84]  # Used for the ring model if it's a planet with rings.
    mVector1: Annotated[basic.cTkVector3, 0x90]
    mVector2: Annotated[basic.cTkVector3, 0xA0]
    mVector3: Annotated[basic.cTkVector3, 0xB0]
    # Found at the bottom of cGcSpacePoiSiteComponent::OnActivate
    mbIsActivated: Annotated[bool, Field(c_bool, 0xC9)]

    @function_hook("40 55 57 48 8D AC 24 ? ? ? ? 48 81 EC ? ? ? ? 48 8B F9 0F 29 BC 24")
    def Update(self, this: "c_arg_p[cGcSolarSystemMapObject]", lfTimeStep: Annotated[float, c_float]): ...


class cGcFrontendPageSolarSystemMap(PartialStruct):
    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 48 89 4C 24 ? 57 41 56")
    def OnMarkerPlaced(
        self,
        this: "c_arg_p[cGcFrontendPageSolarSystemMap]",
        lpMarker: c_arg_p[cGcSolarSystemMapObject],
    ): ...

    @function_hook("48 8B C4 48 89 50 ? 56 48 81 EC")
    def Update(
        self, this: "c_arg_p[cGcFrontendPageSolarSystemMap]", lfTimeStep: Annotated[float, c_float]
    ): ...


class cGcSolarSystemMap(PartialStruct):
    mSettings: Annotated[nmse.cGcSolarSystemMapSettings, 0x0]
    mRootNode: Annotated[basic.TkHandle, 0x1510]
    mbRootNodeIsActive: Annotated[bool, Field(c_bool, 0x1514)]
    maAssociatedMapObjects: Annotated[
        tuple[cGcSolarSystemMapObject, ...],
        Field(cGcSolarSystemMapObject * 0x40, 0x1520),
    ]

    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 48 83 EC ? 48 8B F1 E8 ? ? ? ? 48 8D 8E")
    def cGcSolarSystemMap(self, this: "c_arg_p[cGcSolarSystemMap]"): ...

    @function_hook(
        "48 8B C4 55 41 57 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 48 89 58 ? 4C 8B F9 48 89 70 ? 48 89 78"
    )
    def Update(self, this: "c_arg_p[cGcSolarSystemMap]", lfTimeStep: Annotated[float, c_float]): ...


class cGcSpacePoiGenerator(Structure):
    @function_hook("4C 8B DC 4D 89 43 ? 49 89 4B ? 55 41 55")
    def Generate(
        self,
        this: "c_arg_p[cGcSpacePoiGenerator]",
        lpGalaxyAttributes: c_arg_p[cGcGalaxyAttributesAtAddress],
        lpSpacePoiPositions: c_arg_p[basic.cTkFixedArray[basic.cTkVector3, 0x20]],
    ): ...


class PlanetGenerationQuery(Structure): ...


class cGcPlanetGenerator(Structure):
    @function_hook(
        "48 89 5C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 55 41 54 41 55 41 56 41 57 48 8D AC 24 ? ? ? ? 48 81 EC ? "
        "? ? ? 4D 8B F8 C6 85"
    )
    def Generate(
        self,
        this: "c_arg_p[cGcPlanetGenerator]",
        lPlanetData: c_arg_p[nmse.cGcPlanetData],
        lGenerationData: c_arg_p[nmse.cGcPlanetGenerationInputData],
        lpPlanet: c_arg_p[cGcPlanet],
    ): ...

    @function_hook(
        "48 8B C4 48 89 50 ? 48 89 48 ? 55 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 48 89 58 ? 48 89 70 ? 49 8B F0"
    )
    def GenerateCreatureRoles(
        self,
        this: "c_arg_p[cGcPlanetGenerator]",
        lPlanetData: c_arg_p[nmse.cGcPlanetData],
        lUA: c_uint64,
    ): ...

    @function_hook(
        "48 8B C4 48 89 50 ? 55 53 56 57 41 54 41 55 41 56 41 57 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 0F 29 70 "
        "? 33 F6"
    )
    def GenerateCreatureInfo(
        self,
        this: "c_arg_p[cGcPlanetGenerator]",
        lPlanetData: c_arg_p[nmse.cGcPlanetData],
        lRole: c_arg_p[nmse.cGcCreatureRoleData],
    ): ...

    @function_hook(
        "4C 89 4C 24 ? 48 89 54 24 ? 55 53 56 57 41 54 41 55 41 56 41 57 48 8D AC 24 ? ? ? ? B8 ? ? ? ? E8 ? "
        "? ? ? 48 2B E0 49 8B F0"
    )
    def GenerateQueryInfo(
        self,
        this: "c_arg_p[cGcPlanetGenerator]",
        lQueryData: c_arg_p[PlanetGenerationQuery],
        lGenerationData: c_arg_p[nmse.cGcPlanetGenerationInputData],
        lUA: c_uint64,
    ): ...

    @function_hook(
        "48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 41 54 41 56 41 57 48 83 EC ? 4C 8B F9 0F 29 "
        "74 24"
    )
    def FillCreatureSpawnDataFromDescription(
        self,
        this: "c_arg_p[cGcPlanetGenerator]",
        lRole: c_arg_p[nmse.cGcCreatureRoleData],
        lSpawnData: c_arg_p[nmse.cGcCreatureSpawnData],
        lPlanetData: c_arg_p[nmse.cGcPlanetData],
    ): ...

    @function_hook("48 89 4C 24 ? 53 57 41 55 41 56 41 57 48 83 EC ? 48 63 9A")
    def GenerateCreatureSpawnData(
        self,
        this: "c_arg_p[cGcPlanetGenerator]",
        lPlanetData: c_arg_p[nmse.cGcPlanetData],
    ): ...


class cGcSolarSystem(PartialStruct):
    # These can be found in cGcSolarSystem::cGcSolarSystem
    mSolarSystemData: Annotated[nmse.cGcSolarSystemData, 0x0]
    mUA: Annotated[int, Field(c_uint64, 0x26B0)]
    mGalaxyAttributes: Annotated[cGcGalaxyAttributesAtAddress, 0x26C0]
    maPlanets: Annotated[tuple[cGcPlanet, ...], Field(cGcPlanet * 6, 0x2E30)]
    miPrimaryPlanet: Annotated[int, Field(c_int32, 0x5188D0)]
    mSolarSystemMap: Annotated[cGcSolarSystemMap, 0x51BC20]
    # mSolarSystemMapMarker: Annotated[_Pointer[cGcSolarSystemMapMarker], 0x520270]
    mPlanetGenerator: Annotated[cGcPlanetGenerator, 0x522B40]
    mSolarSystemGenerator: Annotated[cGcSolarSystemGenerator, 0x523750]
    mSpacePoiGenerator: Annotated[cGcSpacePoiGenerator, 0x523E30]
    # Found in cGcPlayerState::StoreCurrentSystemSpaceStationEndpoint
    mSpaceStationNode: Annotated[basic.TkHandle, 0x523E60]

    @function_hook("48 89 5C 24 ? 48 89 74 24 ? 57 48 83 EC ? 0F 29 74 24 ? 48 8B F9 48 8B D9")
    def cGcSolarSystem(self, this: "c_arg_p[cGcSolarSystem]"): ...

    @function_hook("48 8B C4 55 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 83 3D")
    def Construct(self, this: "c_arg_p[cGcSolarSystem]"): ...

    @function_hook("40 55 53 56 57 41 56 48 8B EC 48 83 EC ? 83 3D")
    def OnLeavePlanetOrbit(self, this: "c_arg_p[cGcSolarSystem]", lbAnnounceOSD: Annotated[bool, c_bool]):
        """lbAnnounceOSD not used."""
        ...

    @function_hook(
        "48 8B C4 48 89 58 ? 48 89 70 ? 55 57 41 54 41 56 41 57 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 45 33 F6"
    )
    def OnEnterPlanetOrbit(self, this: "c_arg_p[cGcSolarSystem]", lbAnnounceOSD: Annotated[bool, c_bool]): ...

    @function_hook(
        "48 8B C4 55 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 48 89 58 ? 48 89 70 ? 48 8B F1 48 89 78 ? 49 8B F8"
    )
    def Generate(
        self,
        this: "c_arg_p[cGcSolarSystem]",
        lbUseSettingsFile: Annotated[bool, c_bool],
        lSeed: c_arg_p[basic.GcSeed],
    ): ...

    @function_hook("48 8B C4 55 53 56 57 41 55 41 57 48 8D 6C 24")
    def Update(self, this: "c_arg_p[cGcSolarSystem]", lfTimeStep: Annotated[float, c_float]): ...

    @function_hook("4C 8B DC 53 48 81 EC ? ? ? ? 48 83 B9")
    def UpdateSunLock(self, this: "c_arg_p[cGcSolarSystem]", lfTimeStep: Annotated[float, c_float]): ...

    @function_hook("48 89 5C 24 ? 48 89 7C 24 ? 55 48 8D AC 24 ? ? ? ? 48 81 EC ? ? ? ? 48 8B D9 C6 85")
    def GetName(self, this: "c_arg_p[cGcSolarSystem]", lNameString: c_arg_p[basic.cTkFixedString0x80]): ...

    # Sadly hooking this function seems to crash the game :(
    # @function_hook("F3 0F 10 0D ? ? ? ? 33 C0 F3 0F 10 91")
    # def GetStarCount(
    #     self,
    #     this: "c_arg_p[cGcSolarSystem]",
    # ) -> Annotated[int, c_int64]:
    #     ...


class cGcPlayerEnvironment(PartialStruct):
    mPlayerTM: Annotated[basic.cTkMatrix34, Field(basic.cTkMatrix34, 0x0)]
    mUp: Annotated[basic.Vector3f, Field(basic.Vector3f, 0x40)]

    # Found below the call to cTkDynamicGravityControl::GetGravity in cGcPlayerEnvironment::Update
    miNearestPlanetIndex: Annotated[int, Field(c_uint32, 0x2BC)]
    mfDistanceFromPlanet: Annotated[float, Field(c_float, 0x2C0)]
    mfNearestPlanetSealevel: Annotated[float, Field(c_float, 0x2C4)]
    mNearestPlanetPos: Annotated[basic.Vector3f, Field(basic.Vector3f, 0x2D0)]
    mbInsidePlanetAtmosphere: Annotated[bool, Field(c_bool, 0x2EC)]
    meLocation: Annotated[
        enums.EnvironmentLocation.Enum,
        Field(c_enum32[enums.EnvironmentLocation.Enum], 0x468),
    ]
    meLocationStable: Annotated[
        enums.EnvironmentLocation.Enum,
        Field(c_enum32[enums.EnvironmentLocation.Enum], 0x474),
    ]

    @function_hook("48 83 EC ? 80 B9 ? ? ? ? ? C6 04 24")
    def IsOnboardOwnFreighter(self, this: "c_arg_p[cGcPlayerEnvironment]") -> Annotated[bool, c_bool]: ...

    @function_hook(
        "8B 81 ? ? ? ? 83 F8 ? 74 ? 83 C0 ? 83 F8 ? 76 ? 32 C0 C3 B0 ? C3 CC CC CC CC CC CC CC 48 83 EC"
    )
    def IsOnPlanet(self, this: "c_arg_p[cGcPlayerEnvironment]") -> Annotated[bool, c_bool]: ...

    @function_hook(
        "48 8B C4 F3 0F 11 48 ? 48 89 48 ? 55 53 56 57 41 54 41 55 41 56 41 57 48 8D A8 ? ? ? ? 48 81 EC ? ? "
        "? ? 0F 29 70 ? 4C 8B F1 0F 29 78 ? 48 8D 0D"
    )
    def Update(
        self,
        this: "c_arg_p[cGcPlayerEnvironment]",
        lfTimeStep: Annotated[float, c_float],
    ): ...


class cGcSky(PartialStruct):
    eStormState = enums.eStormState

    # Found in cGcSky::SetSunAngle
    mfSolarSunAngle: Annotated[float, Field(c_float, 0x4F0)]
    mSunDirection: Annotated[basic.Vector3f, Field(basic.Vector3f, 0x500)]
    mLightDirection: Annotated[basic.Vector3f, Field(basic.Vector3f, 0x510)]
    mSunAxis: Annotated[basic.Vector3f, Field(basic.Vector3f, 0x520)]
    mRelativeUp: Annotated[basic.Vector3f, Field(basic.Vector3f, 0x530)]

    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 56 57 41 54 41 56 41 57 48 83 EC ? 4C 8B 15")
    def SetStormState(
        self,
        this: "c_arg_p[cGcSky]",
        leNewState: Annotated[eStormState, c_enum32[eStormState]],
    ): ...

    @function_hook("40 53 48 83 EC ? 0F 28 C1 0F 29 7C 24 ? F3 0F 5E 05")
    def SetSunAngle(self, this: "c_arg_p[cGcSky]", lfAngle: Annotated[float, c_float]): ...

    @function_hook("48 8B C4 55 53 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 0F 29 70")
    def Update(self, this: "c_arg_p[cGcSky]", lfTimeStep: Annotated[float, c_float]): ...

    @function_hook("48 8B C4 48 89 58 ? 57 48 81 EC ? ? ? ? 4C 8B 05 ? ? ? ? 48 8B D9 8B 89")
    def UpdateSunPosition(self, this: "c_arg_p[cGcSky]", lfAngle: Annotated[float, c_float]): ...


class cGcEnvironment(PartialStruct):
    # Passed into cGcSky::Update but offset includes the offset of cGcEnvironment.
    mSky: Annotated[cGcSky, 0x10]
    # Passed into cGcPlayerEnvironment::Update
    mPlayerEnvironment: Annotated[cGcPlayerEnvironment, 0x8C0]

    @function_hook(
        "48 8B C4 48 89 48 ? 55 53 56 57 41 54 41 55 41 56 41 57 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 0F 29 70 "
        "? 4C 8B F9"
    )
    def UpdateRender(self, this: "c_arg_p[cGcEnvironment]"):
        # TODO: There could be a few good functions to get which are called in here...
        ...

    @function_hook("40 55 56 48 8D 6C 24 ? 48 81 EC ? ? ? ? 66 0F 6F 05")
    def Update(self, this: "c_arg_p[cGcEnvironment]", lfTimeStep: Annotated[float, c_float]): ...


class cGcPlayerExperienceDirector(PartialStruct):
    mpSpawnTable: Annotated[_Pointer[nmse.cGcExperienceSpawnTable], 0xDC0]

    @function_hook(
        "48 8B C4 48 89 58 ? 55 56 57 41 54 41 55 41 56 41 57 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 48 8B 99 ? ? "
        "? ? 48 8B F1 0F 29 70 ? 0F 29 78 ? 66 0F 6F 3D"
    )
    def Update(
        self,
        this: "c_arg_p[cGcPlayerExperienceDirector]",
        lfTimeStep: Annotated[float, c_float],
    ): ...


class cGcEcosystem(Structure):
    @function_hook(
        "48 8B C4 48 89 58 ? 48 89 48 ? 55 56 57 41 54 41 55 41 56 41 57 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? "
        "0F 29 70 ? 45 33 F6"
    )
    def Update(self, this: "c_arg_p[cGcEcosystem]", lfTimeStep: Annotated[float, c_float]): ...


class cGcFishingData(PartialStruct):
    @function_hook("48 8B C4 44 89 48 ? 4C 89 40 ? 48 89 50 ? 48 89 48 ? 55 53 48 8D A8")
    def GetRandomFish(
        self,
        this: "c_arg_p[cGcFishingData]",
        lpPos: c_arg_p[basic.cTkVector3],
        lpID: c_arg_p[basic.TkID0x10],
        leQuality: Annotated[enums.cGcItemQuality, c_enum32[enums.cGcItemQuality]],
        lpMass: c_arg_p[c_float],
        lUnknown: c_int32,
    ) -> Annotated[int, c_uint64]:  # presumably nmse.cGcFishData
        """Get a random fish.
        This is called when the bobber hits the water.
        lpMass is set within the function and the value is determined by cGcFishingData::GetRandomFishMass."""
        ...


class cGcFishLaser(PartialStruct):
    class eMode(IntEnum):
        Inactive = 0x0
        Error = 0x2
        Chase = 0x5
        Escaped = 0x7

    @function_hook("48 89 5C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 55 48 8D AC 24 ? ? ? ? 48 81 EC ? ? ? ? 8D 42")
    def OnModeChanged(
        self,
        this: "c_arg_p[cGcFishLaser]",
        mePrevMode: Annotated[eMode, c_enum32[eMode]],
        meNewMode: Annotated[eMode, c_enum32[eMode]],
    ): ...

    @function_hook("40 53 48 83 EC ? 8B 41 ? 48 8B D9 3B D0")
    def SetMode(self, this: "c_arg_p[cGcFishLaser]", meMode: Annotated[eMode, c_enum32[eMode]]): ...


class cGcFishManager(PartialStruct):
    # Assigned from cGcFishingData.GetRandomFish
    mCurrentFish: Annotated[_Pointer[nmse.cGcFishData], 0x1C8]

    @function_hook("F3 0F 11 4C 24 ? 55 57 48 8D AC 24 ? ? ? ? 48 81 EC ? ? ? ? 44 0F 29 8C 24")
    def Update(self, this: "c_arg_p[cGcFishManager]", lfTimeStep: Annotated[float, c_float]): ...

    @function_hook("48 8B C4 48 89 58 ? 48 89 78 ? 55 48 8D 68 ? 48 81 EC ? ? ? ? 80 79")
    def SetFishing(self, this: "c_arg_p[cGcFishManager]", lpFishLaser: c_arg_p[cGcFishLaser]): ...


class cGcMarkerPoint(PartialStruct):
    # Size found in the vector allocator in cGcMarkerList::TryAddMarker
    _total_size_ = 0x2B0
    # Found in cGcMarkerPoint::Reset
    # Note: These first 2 I'm not sure about...
    mPosition: Annotated[basic.cTkPhysRelVec3, 0x20]
    mCenterOffset: Annotated[basic.Vector3f, 0x40]
    mCustomName: Annotated[basic.cTkFixedString0x40, 0x58]
    mCustomSubtitle: Annotated[basic.cTkFixedString0x80, 0x98]
    maCustomIcons: Annotated[tuple[int, int, int], Field(c_int32 * 3, 0x118)]
    mNode: Annotated[basic.TkHandle, 0x124]
    mModelNode: Annotated[basic.TkHandle, 0x128]
    mEntranceNode: Annotated[basic.TkHandle, 0x12C]
    meBuildingClass: Annotated[
        c_enum8[enums.cGcBuildingClassification],
        Field(c_enum8[enums.cGcBuildingClassification], 0x138),
    ]
    meType: Annotated[c_enum8[enums.cGcMarkerType], 0x291]

    @static_function_hook("40 53 48 83 EC ? 33 C0 0F 57 C0 0F 11 01 48 8B D9")
    @staticmethod
    def cGcMarkerPoint(address: c_uint64):
        """Construct an instance of the cGcMarkerPoint at the provided address"""
        ...

    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 48 83 EC ? 0F 28 05 ? ? ? ? 48 8D 79")
    def Reset(self, this: "c_arg_p[cGcMarkerPoint]"): ...

    @function_hook("40 55 53 56 57 41 54 48 8D 6C 24 ? 48 81 EC ? ? ? ? 0F B6 99")
    def Update(self, this: "c_arg_p[cGcMarkerPoint]"): ...

    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 48 83 EC ? 48 8B F9 48 8B F2")
    def IsEqual(
        self,
        this: "c_arg_p[cGcMarkerPoint]",
        lOther: "c_arg_p[cGcMarkerPoint]",
        a3: c_uint64,
    ) -> Annotated[bool, c_bool]:
        """Check to see if two markers are equal. This will check a number of properties, including their
        position."""
        ...


class cGcMarkerList(PartialStruct):
    maMarkerObjects: Annotated[basic.TkStd.tk_vector[cGcMarkerPoint], 0x0]

    @function_hook("48 89 5C 24 ? 55 57 41 56 48 83 EC ? 40 32 ED")
    def RemoveMarker(
        self,
        this: "c_arg_p[cGcMarkerList]",
        lExampleMarker: c_arg_p[cGcMarkerPoint],
    ) -> Annotated[int, c_uint64]: ...

    @function_hook("40 57 41 54 41 56")
    def TryAddMarker(
        self,
        this: "c_arg_p[cGcMarkerList]",
        lPoint: c_arg_p[cGcMarkerPoint],
        lbUpdateTime: Annotated[bool, c_bool],
    ) -> c_char: ...


class cGcScanManager(PartialStruct):
    mMarkerList: Annotated[cGcMarkerList, 0x2310]

    @function_hook(
        "48 89 4C 24 ? 55 53 56 57 41 55 41 56 41 57 48 8D AC 24 ? ? ? ? B8 ? ? ? ? E8 ? ? ? ? 48 2B E0 0F "
        "29 B4 24"
    )
    def UpdateConstantMarkers(self, this: "c_arg_p[cGcScanManager]"): ...

    @function_hook("48 89 4C 24 ? 55 53 56 41 54 41 57 48 8D AC 24 ? ? ? ? B8")
    def UpdateScannableMarkers(self, this: "c_arg_p[cGcScanManager]"): ...


class cGcWarpJumpTarget(PartialStruct):
    mTargetSystem: Annotated[cGcGalacticSolarSystemAddress, 0x0]


class cGcSpaceshipWarp(PartialStruct):
    class eWarpEffectType(IntEnum):
        # Might not be right. The below is from 4.13 with any known modifications.
        Normal = 0x0
        Teleport = 0x1
        ToNextGalaxy = 0x2
        BlackHole = 0x3

        GalaxyMap = 0x5
        Portal = 0x6
        PortalStorySpace = 0x7
        PortalStoryPlanet = 0x8
        PortalCommunity = 0x9
        Freighter = 0xA
        NexusExit = 0xB
        FreighterMegaWarp = 0xC
        FakePortalTeleport = 0xD

    class eWarpState(IntEnum):
        # These are just the definitions from 4.13, but I don't think they've changed...
        # This seems to cycle from 0 -> 8 sequentially whilst warping and resets to 0 when the warp is fully
        # complete.
        None_ = 0x0
        Charge = 0x1
        EnterTunnel = 0x2
        WarpTunnel = 0x3
        WaitForGeneration = 0x4
        RespawnPlayer = 0x5
        ExitTunnel = 0x6
        WarpSlowdown = 0x7
        RenderDebug = 0x8

    mJumpTarget: Annotated[cGcWarpJumpTarget, 0x10]
    meWarpState: Annotated[c_enum32[eWarpState], 0x9C]
    mfWarpTimeTotal: Annotated[float, Field(c_float, 0xA8)]
    mePulseDriveState: Annotated[c_enum32[enums.EPulseDriveState], 0xAC]
    mfPulseDriveTimer: Annotated[float, Field(c_float, 0xBC)]
    mfPulseDriveFuelTimer: Annotated[float, Field(c_float, 0xC0)]
    mWarpInDestinationTM: Annotated[basic.cTkMatrix34, 0x4A0]
    meCurrentWarpEffect: Annotated[c_enum32[eWarpEffectType], 0x5F0]

    @function_hook("40 55 56 48 8D AC 24 ? ? ? ? 48 81 EC ? ? ? ? 8B 81")
    def Update(
        self,
        this: "c_arg_p[cGcSpaceshipWarp]",
        lfTimeStep: Annotated[float, c_float],
    ): ...

    @function_hook("F3 0F 11 4C 24 ? 55 53 56 41 54 41 55 48 8D AC 24")
    def UpdatePulseDrive(
        self,
        this: "c_arg_p[cGcSpaceshipWarp]",
        lfTimeStep: Annotated[float, c_float],
    ): ...

    @function_hook("48 89 4C 24 ? 53 48 83 EC ? 48 89 6C 24")
    def GetPulseDriveFuelFactor(self, this: "c_arg_p[cGcSpaceshipWarp]") -> Annotated[float, c_float]: ...

    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 41 56 48 83 EC ? 41 8D 40")
    def WarpToDistantSystem(
        self,
        this: "c_arg_p[cGcSpaceshipWarp]",
        lJumpTarget: c_arg_p[cGcWarpJumpTarget],
        leEffectType: Annotated[eWarpEffectType, c_enum32[eWarpEffectType]],
        lbSilent: Annotated[bool, c_bool],
    ): ...

    @function_hook("48 89 5C 24 ? 48 89 74 24 ? 57 48 83 EC ? 89 91")
    def Prepare(
        self,
        this: "c_arg_p[cGcSpaceshipWarp]",
        leEffectType: Annotated[eWarpEffectType, c_enum32[eWarpEffectType]],
        lbSilent: Annotated[bool, c_bool],
    ): ...


class cGcSimulation(PartialStruct):
    # Passed in to cGcScanManager::UpdateConstantMarkers
    mScanManager: Annotated[cGcScanManager, 0xF1B0]
    # Found in cGcSimulation::Update. Passed into cGcEnvironment::Update.
    mEnvironment: Annotated[cGcEnvironment, 0xAC930]
    mSky: Annotated[cGcSky, 0xACA30]
    mEcosystem: Annotated[cGcEcosystem, 0xB3CA0]
    mFishManager: Annotated[cGcFishManager, 0x25D5F0]
    # Found in cGcSimulation::Update. Passed into cGcSolarSystem::Update.
    mpSolarSystem: Annotated[_Pointer[cGcSolarSystem], 0x25E0A0]
    mWarp: Annotated[cGcSpaceshipWarp, 0x25E0C0]
    mPlayerExperienceDirector: Annotated[cGcPlayerExperienceDirector, 0x25E830]
    # Found in cGcSimulation::Update. Passed into cGcPlayer::Update
    mPlayer: Annotated[cGcPlayer, 0x25F870]
    # Found in cGcSimulation::Construct
    mSimulationRootNode: Annotated[basic.TkHandle, 0x265AC0]
    maGroupNodes: Annotated[tuple[basic.TkHandle, ...], Field(basic.TkHandle * 0xD, 0x265AC4)]
    # In cGcSimulation::Update
    mCurrentUA: Annotated[int, Field(c_uint64, 0x265B20)]

    def group_node(self, name: constants.kaNodeNames) -> basic.TkHandle | None:
        """Get the node handle associated with the name."""
        if name in (node_names := get_args(constants.kaNodeNames)):
            return self.maGroupNodes[node_names.index(name)]

    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 48 83 EC ? 33 C0 0F 29 74 24")
    def cGcSimulation(self, this: "c_arg_p[cGcSimulation]"): ...

    @function_hook("48 89 5C 24 ? 55 56 57 41 54 41 55 41 56 41 57 48 8D 6C 24 ? 48 81 EC ? ? ? ? 45 33 FF")
    def Construct(self, this: "c_arg_p[cGcSimulation]"): ...

    @function_hook("48 8B C4 55 48 8D 6C 24 ? 48 81 EC ? ? ? ? 44 0F 29 98")
    def Update(
        self,
        this: "c_arg_p[cGcSimulation]",
        leMode: c_uint32,  # SimulationUpdateMode
        lfTimeStep: Annotated[float, c_float],
    ): ...

    @function_hook("40 53 48 83 EC ? 48 83 B9 ? ? ? ? ? 48 8B DA")
    def WarpToSystem(
        self,
        this: "c_arg_p[cGcSimulation]",
        lSolarSystemToWarpTo: c_arg_p[cGcGalacticSolarSystemAddress],
    ): ...


class cGcHUDLayer(PartialStruct):
    # This is unchanged from 4.13
    _total_size_ = 0xB0

    mpData: Annotated[_Pointer[nmse.cGcHUDLayerData], 0xA0]


class cGcHUDImage(PartialStruct):
    # This is unchanged from 4.13
    _total_size_ = 0xD0

    mpData: Annotated[_Pointer[nmse.cGcHUDImageData], 0x90]
    mColourStart: Annotated[basic.Colour, 0xA0]
    mColourEnd: Annotated[basic.Colour, 0xB0]


class cGcHUDText(PartialStruct):
    # This is unchanged from 4.13
    _total_size_ = 0x280

    mBuffer: Annotated[basic.cTkFixedWString0x100, 0x0]
    mpData: Annotated[_Pointer[nmse.cGcHUDTextData], 0x270]


class cGcHUD(PartialStruct):
    # This is unchanged from 4.13
    _total_size_ = 0x20040
    maLayers: Annotated[tuple[cGcHUDLayer, ...], Field(cGcHUDLayer * 0x80, 0x10)]
    miNumLayers: Annotated[int, Field(c_int32, 0x5810)]
    maImages: Annotated[tuple[cGcHUDImage, ...], Field(cGcHUDImage * 0x80, 0x5820)]
    miNumImages: Annotated[int, Field(c_int32, 0xC020)]
    maTexts: Annotated[tuple[cGcHUDText, ...], Field(cGcHUDText * 0x80, 0xC030)]
    miNumTexts: Annotated[int, Field(c_int32, 0x20030)]

    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 41 56 41 57 48 83 EC ? 33 ED 4C 8B F1 89 29")
    def cGcHUD(self, this: "c_arg_p[cGcHUD]"): ...


class cGcHUDMarker(PartialStruct):
    _total_size_ = 0x1BB0

    mColour: Annotated[basic.Colour, 0x0]
    mData: Annotated[cGcMarkerPoint, 0x10]

    @function_hook(
        "48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 41 56 48 83 EC ? 48 8B F9 48 83 C1"
    )
    def cGcHUDMarker(self, this: "c_arg_p[cGcHUDMarker]"): ...


class cGcPlayerHUD(cGcHUD):
    # Found in cGcPlayerHUD::cGcPlayerHUD
    mHelmetGUI: Annotated[cGcNGui, 0x20040]
    mCrosshairGui: Annotated[cGcNGui, 0x204C0]
    mHelmetLines: Annotated[cGcNGui, 0x20940]
    mQuickMenu: Annotated[cGcNGuiLayer, 0x20DC8]
    maMarkers: Annotated[tuple[cGcHUDMarker, ...], Field(cGcHUDMarker * 0x80, 0x20FE0)]
    mShieldPanelBasePos: Annotated[basic.Vector2f, 0xFEAF4]
    mHazardPanelBasePos: Annotated[basic.Vector2f, 0xFEAFC]
    mWeaponPanelBasePos: Annotated[basic.Vector2f, 0xFEB04]
    mIndicatorPanelBasePos: Annotated[basic.Vector2f, 0xFEB0C]
    mBuildInfoPanelBasePos: Annotated[basic.Vector2f, 0xFEB14]
    mOSDMessagePanelBasePos: Annotated[basic.Vector2f, 0xFEB1C]
    mMissionMessagePanelBasePos: Annotated[basic.Vector2f, 0xFEB24]
    mMissionDetailMessageBasePos: Annotated[basic.Vector2f, 0xFEB2C]
    # Found in cGcPlayerHUD::LoadData
    # TODO: There are loads more which can be added by someone who has too much time/resources.
    mpHUDShieldLayer: Annotated[_Pointer[cGcNGuiLayer], 0x112608]
    mpShieldBarLayer: Annotated[_Pointer[cGcNGuiLayer], 0x112610]
    mpShieldIconLayer: Annotated[_Pointer[cGcNGuiLayer], 0x112618]
    mpShieldTechLayer: Annotated[_Pointer[cGcNGuiLayer], 0x112620]
    mpHealthIconsLayer: Annotated[_Pointer[cGcNGuiLayer], 0x112628]
    mpHUDWeaponLayer: Annotated[_Pointer[cGcNGuiLayer], 0x112630]

    @function_hook(
        "48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 41 56 48 83 EC ? 0F 29 74 24 ? 48 8B F9 E8 "
        "? ? ? ? 48 8D 9F"
    )
    def cGcPlayerHUD(self, this: "c_arg_p[cGcPlayerHUD]"): ...

    @function_hook("48 8B C4 55 57 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 48 8B 91")
    def RenderIndicatorPanel(self, this: "c_arg_p[cGcPlayerHUD]"): ...

    @function_hook("48 8B C4 48 89 48 ? 55 41 56 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 48 83 B9")
    def RenderWeaponPanel(self, this: "c_arg_p[cGcPlayerHUD]"): ...

    @function_hook("48 8B C4 55 53 56 57 41 55 41 56 48 8D 68")
    def RenderCrosshair(self, this: "c_arg_p[cGcPlayerHUD]"): ...

    @function_hook("F3 0F 11 4C 24 ? 55 41 55 48 8D AC 24")
    def Update(self, this: "c_arg_p[cGcPlayerHUD]", lfTimeStep: Annotated[float, c_float]): ...

    @function_hook("48 89 5C 24 ? 48 89 74 24 ? 55 57 41 54 41 56 41 57 48 8B EC 48 83 EC ? 4C 8D B1")
    def LoadData(self, this: "c_arg_p[cGcPlayerHUD]"): ...

    @function_hook("40 55 56 48 8D 6C 24 ? 48 81 EC ? ? ? ? 8B 05")
    def RenderHeadsUp(self, this: "c_arg_p[cGcPlayerHUD]"): ...


class cGcQuickMenu(Structure):
    @function_hook(
        "48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 41 56 48 83 EC ? 48 8D 79 ? 0F 29 74 24"
    )
    def cGcQuickMenu(self, this: "c_arg_p[cGcQuickMenu]"): ...


class cGcHUDManager(PartialStruct):
    mpData: Annotated[_Pointer[nmse.cGcHUDManagerData], 0x8]
    # Found in cGcHUDManager::cGcHUDManager
    mPlayerHUD: Annotated[cGcPlayerHUD, 0xA0]
    mShipHUD: Annotated[cGcShipHUD, 0xED570]
    mQuickMenu: Annotated[cGcQuickMenu, 0x116550]
    mChargingInventory: Annotated[cGcInventoryStore, 0x125100]

    @function_hook("48 89 5C 24 ? 48 89 74 24 ? 57 48 83 EC ? 33 F6 48 8B F9 48 89 71 ? 48 89 71")
    def cGcHUDManager(self, this: "c_arg_p[cGcHUDManager]", a2: c_bool): ...

    @function_hook("48 89 5C 24 ? 55 56 57 48 81 EC ? ? ? ? 4C 8B 89")
    def RemoveOSDMessage(
        self,
        this: "c_arg_p[cGcHUDManager]",
        message: Annotated[str, c_char_p],
    ) -> Annotated[bool, c_bool]: ...

    @function_hook(
        "48 89 5C 24 ? 48 89 74 24 ? 55 57 41 54 41 56 41 57 48 8D AC 24 ? ? ? ? 48 81 EC ? ? ? ? 48 8B F9 "
        "45 33 E4"
    )
    def Construct(self, this: "c_arg_p[cGcHUDManager]"): ...


class cGcPlayerWeapon(PartialStruct):
    # Found in cGcPlayerWeapon::GetChargeTime
    meWeaponMode: Annotated[int, Field(c_uint32, 0xF6C)]
    # Found in cGcPlayerWeapon::Update below the call to cGcPlayerState::GetStatValue with leStat = 6
    mfHeatTime: Annotated[float, Field(c_float, 0x2310)]
    mfCoolSpeed: Annotated[float, Field(c_float, 0x2318)]
    mbOverheat: Annotated[bool, Field(c_bool, 0x231C)]
    # The number here has probably changed...
    maiAmmo: Annotated[list[int], Field(c_int32 * 19, 0x23F0)]
    mbCharging: Annotated[bool, Field(c_bool, 0x24F6)]
    mfChargeTime: Annotated[float, Field(c_float, 0x24F8)]
    # Found above the call to cGcPlayerWeapon::GetChargeTime in cGcPlayerWeapon::Update

    @function_hook("48 83 EC ? 48 63 81 ? ? ? ? 83 F8")
    def GetChargeFactor(self, this: "c_arg_p[cGcPlayerWeapon]") -> Annotated[float, c_float]: ...

    @function_hook("48 83 EC ? 48 63 91 ? ? ? ? 8B CA")
    def GetChargeTime(self, this: "c_arg_p[cGcPlayerWeapon]") -> Annotated[float, c_float]: ...

    @function_hook("F3 0F 11 4C 24 ? 55 56 48 8D AC 24 ? ? ? ? B8 ? ? ? ? E8 ? ? ? ? 48 2B E0 80 79")
    def Update(self, this: "c_arg_p[cGcPlayerWeapon]", lfTimeStep: Annotated[float, c_float]): ...


class cGcAlienPuzzleOption(PartialStruct):
    _total_size_ = 0xF8
    Name: Annotated[basic.cTkFixedString[0x20], Field(basic.cTkFixedString[0x20], 0x20)]
    Rewards: Annotated[
        list[basic.cTkFixedString[0x10]],
        Field(basic.cTkDynamicArray[basic.cTkFixedString[0x10]], 0xC0),
    ]


class cGcInteractionComponent(PartialStruct):
    mpData: Annotated[_Pointer[nmse.cGcInteractionComponentData], 0x30]

    @function_hook("44 88 4C 24 ? 44 88 44 24 ? 48 89 54 24 ? 53")
    def GiveReward(
        self,
        this: "c_arg_p[cGcInteractionComponent]",
        lOption: c_arg_p[cGcAlienPuzzleOption],
        lbPeek: Annotated[bool, c_bool],
        lbForceShowMessage: Annotated[bool, c_bool],
        lbForceSilent: Annotated[bool, c_bool],
    ) -> Annotated[int, c_uint64]: ...

    @function_hook("48 8B 81 ? ? ? ? 48 85 C0 74 ? 48 83 B9 ? ? ? ? ? 75 ? 48 83 B9")
    def GetPuzzle(
        self,
        this: "c_arg_p[cGcInteractionComponent]",
    ) -> Annotated[int, c_uint64]:  # cGcAlienPuzzleEntry *
        ...

    @static_function_hook(
        "4C 8B DC 48 83 EC ? 49 C7 43 ? ? ? ? ? 41 C7 43 ? ? ? ? ? 83 FA ? 75 ? 48 8D 05 ? ? ? ? 45 33 C0 49 "
        "89 43 ? 4D 8D 4B ? 49 8D 43 ? 49 89 43 ? 48 8D 15 ? ? ? ? 49 8D 43 ? 49 89 43 ? E8 ? ? ? ? 48 8B 84 "
        "24 ? ? ? ? 48 83 C4 ? C3 48 8D 84 24 ? ? ? ? 48 89 44 24 ? 48 8D 54 24 ? 48 8D 84 24 ? ? ? ? 48 89 "
        "44 24 ? 0F 28 44 24 ? 66 0F 7F 44 24 ? E8 ? ? ? ? 48 8B 84 24 ? ? ? ? 48 83 C4 ? C3 CC CC CC CC CC "
        "CC CC CC CC CC CC CC CC 48 89 5C 24 ? 57 48 83 EC ? 33 FF"
    )
    @staticmethod
    def FindFirstTypedComponent(
        lNodeHandle: basic.TkHandle,
        lbSameModelOnly: Annotated[bool, c_bool],
    ) -> Annotated[int, c_uint64]:  # cGcInteractionComponent *
        ...

    @function_hook("40 55 41 55 41 56 48 8D AC 24 ? ? ? ? 48 81 EC ? ? ? ? 4C 8B F1 44 8B EA")
    def DoInteractionEvent(
        self,
        this: "c_arg_p[cGcInteractionComponent]",
        leEvent: Annotated[enums.cGcInteractionType, c_enum32[enums.cGcInteractionType]],
        a3: c_uint64,
    ): ...

    @function_hook("40 53 48 83 EC ? 48 8B D9 48 8B 0D ? ? ? ? 8B 93")
    def GetInteractionData(
        self,
        this: "c_arg_p[cGcInteractionComponent]",
    ) -> Annotated[int, c_uint64]:  # cGcInteractionData *
        ...


class cGcFrontendPage(PartialStruct):
    # Found in cGcFrontendPageOptions::DoGameSwitcher
    mpPage: Annotated[_Pointer[cGcNGuiLayer], 0x14478]
    mePage: Annotated[c_enum32[enums.eFrontendPage], 0x14488]

    @function_hook("48 89 6C 24 ? 41 54 41 56 41 57 48 83 EC ? 80 B9")
    def Confirm(
        self,
        this: "c_arg_p[cGcFrontendPage]",
        lpLayer: c_arg_p[cGcNGuiLayer],
        lbInstant: Annotated[bool, c_bool],
        lbSlow: Annotated[bool, c_bool],
        lCustomConfirmationSound: c_arg_p[TkAudioID],
        lbIsSetTouchButton: Annotated[bool, c_bool],
        lbSkipSlowForTouch: Annotated[bool, c_bool],
    ) -> Annotated[bool, c_bool]: ...

    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 4C 89 44 24 ? 56 57 41 56 48 83 EC ? 65 48 8B 04 25")
    def SetPage(
        self,
        this: "c_arg_p[cGcFrontendPage]",
        lePage: Annotated[enums.eFrontendPage, c_enum32[enums.eFrontendPage]],
    ): ...


class cTkNGuiInput(PartialStruct):
    mbControlHeld: Annotated[bool, Field(c_bool, 0x0)]
    mbShiftHeld: Annotated[bool, Field(c_bool, 0x1)]
    mbAltHeld: Annotated[bool, Field(c_bool, 0x2)]
    mfRightStickX: Annotated[float, Field(c_float, 0x4)]
    mfRightStickY: Annotated[float, Field(c_float, 0x8)]
    mfCursorX: Annotated[float, Field(c_float, 0xC)]
    mfCursorY: Annotated[float, Field(c_float, 0x10)]
    mfCursorDeltaX: Annotated[float, Field(c_float, 0x14)]
    mfCursorDeltaY: Annotated[float, Field(c_float, 0x18)]
    mfCursorSpeedModifierX: Annotated[float, Field(c_float, 0x1C)]
    mfCursorSpeedModifierY: Annotated[float, Field(c_float, 0x20)]
    mfMousePosX: Annotated[float, Field(c_float, 0x28)]
    mfMousePosY: Annotated[float, Field(c_float, 0x2C)]
    mfMouseScroll: Annotated[float, Field(c_float, 0x30)]
    # These fields here is where it starts to diverge from the 4.13 definition...
    meMouseButtonState: Annotated[c_enum32[enums.eNGuiInputButtonState], 0x34]
    meMouse2ButtonState: Annotated[c_enum32[enums.eNGuiInputButtonState], 0x38]
    # Middle button?
    meMouse3ButtonState: Annotated[c_enum32[enums.eNGuiInputButtonState], 0x3C]
    meRightThumbState: Annotated[c_enum32[enums.eNGuiInputButtonState], 0x40]
    meUploadButtonState: Annotated[c_enum32[enums.eNGuiInputButtonState], 0x44]
    meTransferButtonState: Annotated[c_enum32[enums.eNGuiInputButtonState], 0x48]
    # the following is either at 0x4C or 0x50
    # meDiscoveryUploadButtonState: Annotated[c_enum32[enums.eNGuiInputButtonState], 0x4C]
    mbCursorIsMouse: Annotated[bool, Field(c_bool, 0x54)]
    mbPadOnly: Annotated[bool, Field(c_bool, 0x55)]
    maElementsPressed: Annotated[
        basic.TkStd.tk_vector[std.pair[cTkNGuiElementID, c_enum8[enums.eNGuiInputType]]],
        0x60,
    ]
    maElementsPressed2: Annotated[
        basic.TkStd.tk_vector[std.pair[cTkNGuiElementID, c_enum8[enums.eNGuiInputType]]],
        0x70,
    ]
    maElementsPressed3: Annotated[
        basic.TkStd.tk_vector[std.pair[cTkNGuiElementID, c_enum8[enums.eNGuiInputType]]],
        0x80,
    ]
    KeyCtrl: Annotated[bool, Field(c_bool, 0xE0)]
    KeyShift: Annotated[bool, Field(c_bool, 0xE1)]
    KeyAlt: Annotated[bool, Field(c_bool, 0xE2)]
    maKeysDown: Annotated[tuple[bool, ...], Field(c_bool * 0x200, 0xE3)]
    maInputCharacters: Annotated[tuple[c_char, ...], Field(c_char * 0x11, 0x2E3)]
    mpDragObject: Annotated[c_uint64, 0x2F8]  # ITkNGuiDraggable *


class cGcFrontendManager(PartialStruct):
    # Passed into cGcNGuiManager::BeginFrame as 2nd argument.
    mGameGuiInput: Annotated[cTkNGuiInput, 0x2360]
    # Found in cGcFrontendManager::cGcFrontendManager
    mFrontendRoot: Annotated[cGcNGuiLayer, 0x2990]
    # Found near the top of cGcFrontendManager::RenderPage
    mPage: Annotated[cGcFrontendPage, 0x2CC0]
    mSolarSystemMapUI: Annotated[cGcFrontendPageSolarSystemMap, 0x59750]

    @function_hook(
        "48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 41 54 41 56 41 57 48 83 EC ? 48 8D 05"
    )
    def cGcFrontendManager(self, this: "c_arg_p[cGcFrontendManager]"): ...

    @function_hook("48 63 81 ? ? ? ? 48 03 C0 83 BC C1 ? ? ? ? ? 75 ? 89 94 C1")
    def QueueFrontendPage(
        self,
        this: "c_arg_p[cGcFrontendManager]",
        lPageToQueue: Annotated[int, c_uint32],
        lfStartDelay: Annotated[float, c_float],
        lpInteraction: c_arg_p[cGcInteractionComponent],
    ): ...

    @function_hook(
        "40 55 53 48 8D AC 24 ? ? ? ? B8 ? ? ? ? E8 ? ? ? ? 48 2B E0 48 89 B4 24 ? ? ? ? 48 89 BC 24"
    )
    def RenderPage(self, this: "c_arg_p[cGcFrontendManager]"): ...

    @function_hook("40 55 56 57 41 57 48 8B EC")
    def Activate(
        self,
        this: "c_arg_p[cGcFrontendManager]",
        lePage: Annotated[enums.eFrontendPage, c_enum32[enums.eFrontendPage]],
        lbTransitionRight: Annotated[bool, c_bool],
    ) -> Annotated[bool, c_bool]:
        """ "Activate and display a FrontendPage on top of the user UI corresponding to lePage."""
        ...

    @function_hook(
        "48 8B C4 48 89 58 ? 55 56 57 41 54 41 55 41 56 41 57 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 44 0F 29 90"
    )
    def UpdateRender(self, this: "c_arg_p[cGcFrontendManager]", lfTimeStep: Annotated[float, c_float]): ...

    @function_hook("48 8B C4 55 53 56 57 41 54 48 8D 68")
    def Render2D(self, this: "c_arg_p[cGcFrontendManager]", a2: c_uint64, a3: c_uint64):
        # Not sure if the call arguments are correct...
        ...

    @function_hook("48 89 5C 24 ? 48 89 74 24 ? 57 48 83 EC ? 66 C7 41")
    def ShowMesssageBox(
        self,
        this: "c_arg_p[cGcFrontendManager]",
        lTitle: c_arg_p[basic.TkID0x20],
        lMessage: c_arg_p[basic.TkID0x20],
        lbSomething: Annotated[bool, c_bool],
    ):
        """
        Display a simple message box on top of an activated FrontendPage only. Does NOT
        displpay over the player HUD.
        """
        ...

    @function_hook("48 8B C4 53 48 81 EC ? ? ? ? 48 89 68 ? 48 8B D9 8B 89")
    def LoadPage(
        self,
        this: "c_arg_p[cGcFrontendManager]",
        lePage: Annotated[enums.eFrontendPage, c_enum32[enums.eFrontendPage]],
    ): ...


class cGcNGuiManager(PartialStruct):
    mpContext: Annotated[_Pointer[nvg.NVGcontext], 0x6A0]

    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 41 56 48 83 EC ? 80 B9")
    def BeginFrame(
        self,
        this: "c_arg_p[cGcNGuiManager]",
        lpInput: c_arg_p[cTkNGuiInput],
        lScreenSize: c_arg_p[basic.Vector2f],
        lbFullscreen: Annotated[bool, c_bool],
        lfPixelRatio: Annotated[float, c_float],
        lbDetectInput: Annotated[bool, c_bool],
    ): ...

    @function_hook("48 89 5C 24 ? 57 48 81 EC ? ? ? ? 80 B9 ? ? ? ? ? 48 8B FA 48 8B D9 0F 84 ? ? ? ? C6 81")
    def EndFrame(
        self,
        this: "c_arg_p[cGcNGuiManager]",
        lpInput: c_arg_p[cTkNGuiInput],
        lbMainScreen: Annotated[bool, c_bool],
    ): ...

    @function_hook("48 8B C4 53 55 56 57 41 54 41 56")
    def BeginInput(
        self,
        this: "c_arg_p[cGcNGuiManager]",
        lpInput: c_arg_p[cTkNGuiInput],
        lActiveArea: c_arg_p[basic.Vector2f],
    ): ...


class cGcVibrationManager(PartialStruct):
    @function_hook(
        "48 89 5C 24 ? 57 48 83 EC ? 48 8B F9 48 83 C1 ? E8 ? ? ? ? 48 8D 14 40 48 8B 47 ? 48 8D 04 D0 48 3B "
        "47 ? 75"
    )
    def SendValue(
        self,
        this: "c_arg_p[cGcVibrationManager]",
        lID: c_arg_p[basic.TkID0x10],
        lfValue: Annotated[float, c_float],
    ) -> Annotated[bool, c_bool]: ...


class cGcApplication(cTkFSM):
    class Data(PartialStruct):
        _total_size_ = 0x986A30
        # These are found in cGcApplication::Data::Data
        mRealityManager: Annotated[cGcRealityManager, 0x60]
        mGameState: Annotated[cGcGameState, 0xEB0]
        mSimulation: Annotated[cGcSimulation, 0x4CD620]
        mHUDManager: Annotated[cGcHUDManager, 0x733190]
        mFrontendManager: Annotated[cGcFrontendManager, 0x87F9F0]
        # Passed into any cGcVibrationManager methods
        mVibrationManager: Annotated[cGcVibrationManager, 0x95BDD0]
        mNGuiManager: Annotated[cGcNGuiManager, 0x95C920]
        mAudioManager: Annotated[cTkAudioManager, 0x95D120]

        @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 48 83 EC ? 33 F6 48 C7 41")
        def Data(self, this: "c_arg_p[cGcApplication.Data]"): ...

    @function_hook("40 53 48 83 EC 20 E8 ? ? ? ? 48 89")
    def Update(self, this: "c_arg_p[cGcApplication]"): ...

    @function_hook("40 57 48 83 EC ? 33 FF 48 89 5C 24 ? 83 3D")
    def Construct(self, this: "c_arg_p[cGcApplication]"): ...  # type: ignore[override]

    # There are tricky to get...
    # The game mostly sets a lot of the fields of the cGcApplication struct in some kind of "baked" way, we
    # don't see the offsets as with other structs, and instead we need to find the object, and then infer the
    # offset from the offset of the cGcApplication object. We can get this by seeing the value passed in to
    # cTkFSM::Construct in cGcApplication::Construct.
    # These properties can be found in cGcApplication::Construct
    mpData: Annotated[_Pointer[Data], 0x38]
    muPlayerSaveSlot: Annotated[int, Field(c_uint32, 0x40)]
    meGameMode: Annotated[int, Field(c_uint32, 0x44)]  # ePresetGameMode
    mbSavingEnabled: Annotated[bool, Field(c_bool, 0x4C)]
    mbPaused: Annotated[bool, Field(c_bool, 0xB8D5)]
    mbMultiplayerActive: Annotated[bool, Field(c_bool, 0xB8D8)]
    mbWindowFocused: Annotated[bool, Field(c_bool, 0xB8D9)]
    mbHasFocus: Annotated[bool, Field(c_bool, 0xB8DA)]


class cGcBeamEffect(Structure):
    @function_hook("40 53 48 83 EC ? 8B 41 ? 48 8B D9 A9 ? ? ? ? 76 ? 25 ? ? ? ? 3D ? ? ? ? 0F 85")
    def Prepare(self, this: "c_arg_p[cGcBeamEffect]"): ...


class cGcLaserBeam(Structure):
    @function_hook("48 89 5C 24 ? 57 48 83 EC ? 48 83 B9 ? ? ? ? ? 0F B6 FA 48 8B D9 77")
    def Fire(self, this: "c_arg_p[cGcLaserBeam]", lbHitOnFirstFrame: Annotated[bool, c_bool]): ...


# TODO: Need to add the offset of this struct to the globals.
class cGcBaseBuildingManager(PartialStruct):
    # Found by subtracting the offset of the field in cGcFrontendPageClaimBase::DoClaimBaseInteraction (which
    # references cGcFrontendPageClaimBase::DoBaseClaimOptions) compared to the offset of
    # cGcBaseBuildingManager::mBaseBuildingManager
    mPlanetPositions: Annotated[tuple[basic.cTkVector3, ...], Field(basic.cTkVector3 * 8, 0x2E0)]
    # Found in cGcBaseBuildingManager::GetBaseRootNode
    mBaseRootNodes: Annotated[basic.TkStd.tk_vector[basic.TkHandle], 0x360]
    mBaseBuildingNode: Annotated[basic.TkHandle, 0x370]

    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 56 57 41 56 48 81 EC ? ? ? ? 49 8B D8 B8")
    def GetBaseRootNode(
        self,
        this: "c_arg_p[cGcBaseBuildingManager]",
        result: c_arg_p[basic.TkHandle],
        luBaseIndex: c_uint64,  # _WORD *
        lbForceUpdateMatrix: c_bool,
    ) -> Annotated[int, c_uint64]:  # TkHandle *
        ...

    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 48 81 EC ? ? ? ? 48 8B E9 49 63 F1")
    def AddHUDMarker(
        self,
        this: "c_arg_p[cGcBaseBuildingManager]",
        leType: Annotated[enums.cGcMarkerType, c_enum32[enums.cGcMarkerType]],
        lWorldMatrix: c_arg_p[basic.cTkBigPos],
        liColourIndex: c_int32,
        lpacName: c_arg_p[basic.cTkFixedString0x40],
    ): ...

    @function_hook(
        "48 8B C4 F3 0F 11 48 ? 55 53 56 57 41 54 41 55 41 56 41 57 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 80 79"
    )
    def Update(self, this: "c_arg_p[cGcBaseBuildingManager]", lfTimeStep: Annotated[float, c_float]): ...

    @function_hook("40 53 48 83 EC ? 66 0F 6F 25")
    def GetBaseBuildingRootMatrix(
        self,
        this: "c_arg_p[cGcBaseBuildingManager]",
        result: c_arg_p[basic.cTkPhysRelVec3],
        luBaseIndex: c_arg_p[c_uint16],
        lUA: c_uint64,
    ) -> Annotated[int, c_uint64]:  # cTkPhysRelMat34 *
        ...

    @function_hook(
        "48 8B C4 48 89 58 ? 48 89 78 ? 55 41 54 41 55 41 56 41 57 48 8D 68 ? 48 81 EC ? ? ? ? 0F 29 70"
    )
    def AddObjectMarker(
        self,
        this: "c_arg_p[cGcBaseBuildingManager]",
        lID: c_arg_p[basic.TkID0x10],
        lObjectHandle: c_uint64,  # Current exe shows this as a pointer, 4.13 shows it as sBaseObjectHandle
        # which is an 8 byte struct.
    ): ...


class cGcBaseSearch(Structure):
    @static_function_hook(
        "48 8B C4 48 89 58 ? 48 89 70 ? 48 89 78 ? 4C 89 60 ? 55 41 56 41 57 48 8D 68 ? 48 81 EC ? ? ? ? 66 "
        "0F 6F 0D ? ? ? ? 0F 57 C0"
    )
    @staticmethod
    def FindNearestBaseInCurrentSystem(
        result: c_uint64,  # BaseIndex *
        lWorldPosition: c_arg_p[basic.Vector3f],  # cTkVector3 *
        leBaseType: c_int32,  # ePersistentBaseTypes
    ) -> Annotated[int, c_uint64]:  # BaseIndex *
        ...


class cGcBuilding(PartialStruct):
    mpPlanet: Annotated[_Pointer[cGcPlanet], 0x70]
    mpData: Annotated[_Pointer[nmse.cGcBuildingSpawnData], 0x78]
    mNode: Annotated[basic.TkHandle, 0x80]
    meScanState: Annotated[int, Field(c_int32, 0xB4)]  # cGcBuilding::eScanState (enum has changed since 4.13)

    @function_hook("4C 8B DC 55 49 8D AB ? ? ? ? 48 81 EC ? ? ? ? 44 8B 81")
    def DestroyIntersectingVolcanoes(self, this: "c_arg_p[cGcBuilding]"): ...

    @function_hook(
        "48 89 5C 24 ? 48 89 74 24 ? 57 48 83 EC ? 83 B9 ? ? ? ? ? 48 8B F9 0F 8D ? ? ? ? C7 81 ? ? ? ? ? ? "
        "? ? 84 D2 0F 85 ? ? ? ? E8"
    )
    def Visited(self, this: "c_arg_p[cGcBuilding]", lbLoad: Annotated[bool, c_bool]): ...


class cGcScanEvent(PartialStruct):
    class eState(IntEnum):
        Adding = 0x0
        Preparing = 0x1
        Complete = 0x2

    mMarker: Annotated[cGcMarkerPoint, Field(cGcMarkerPoint, 0x10)]
    mpEvent: Annotated[
        c_arg_p[nmse.cGcScanEventData],
        Field(c_arg_p[nmse.cGcScanEventData], 0x280),
    ]
    mpBuilding: Annotated[_Pointer[cGcBuilding], 0x288]
    meEventState: Annotated[c_enum32[eState], 0x298]

    @function_hook(
        "48 8B C4 48 89 58 ? 48 89 70 ? 48 89 78 ? 55 41 54 41 55 41 56 41 57 48 8D A8 ? ? ? ? 48 81 EC ? ? "
        "? ? 33 F6"
    )
    def Construct(
        self,
        this: "c_arg_p[cGcScanEvent]",
        leTable: c_int32,  # eScanTable
        lpEvent: c_arg_p[nmse.cGcScanEventData],
        lpBuilding: c_arg_p[cGcBuilding],
        lfStartTime: Annotated[float, c_float],
        lbMostImportant: Annotated[bool, c_bool],
        lpMission: c_uint64,  # std::pair<TkID<128>,cTkSeed> *
    ): ...

    @function_hook("48 8B C4 55 53 56 57 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 0F 29 70 ? 48 8B F9")
    def CalculateMarkerPosition(self, this: "c_arg_p[cGcScanEvent]"): ...

    @function_hook("4C 8B DC 55 57 49 8D AB ? ? ? ? 48 81 EC ? ? ? ? 48 8B 05 ? ? ? ? 48 8B F9 45 0F 29 43")
    def Update(slef, this: "c_arg_p[cGcScanEvent]", lfTimeStep: Annotated[float, c_float]): ...

    @function_hook("48 8B C4 55 53 57 41 54 41 56 41 57")
    def UpdateInteraction(self, this: "c_arg_p[cGcScanEvent]"): ...

    @function_hook("4C 8B DC 55 56 49 8D 6B ? 48 81 EC ? ? ? ? 48 8B 81")
    def UpdateSpaceStationLocation(self, this: "c_arg_p[cGcScanEvent]"): ...


class cGcApplicationLocalLoadState(Structure):
    @function_hook("48 89 5C 24 ? 57 48 83 EC ? 80 B9 ? ? ? ? ? 48 8B F9 BB")
    def GetRespawnReason(self, this: "c_arg_p[cGcApplicationLocalLoadState]") -> Annotated[int, c_int64]: ...


class cTkDynamicGravityControl(PartialStruct):
    class cTkGravityPoint(PartialStruct):
        _total_size_ = 0x30
        mCenter: Annotated[basic.cTkBigPos, 0x0]
        mfStrength: Annotated[float, Field(c_float, 0x20)]
        mfFalloffRadiusSqr: Annotated[float, Field(c_float, 0x24)]
        mfMaxStrength: Annotated[float, Field(c_float, 0x28)]

    class cTkGravityOBB(PartialStruct):
        _total_size_ = 0xA0
        mUp: Annotated[basic.Vector3f, 0x0]
        mfConstantStrength: Annotated[float, Field(c_float, 0x10)]
        mfFalloffStrength: Annotated[float, Field(c_float, 0x14)]
        mTransformInverse: Annotated[basic.cTkMatrix34, 0x20]
        mUntransformedCentre: Annotated[basic.Vector3f, 0x60]
        mOBB: Annotated[basic.cTkAABB, 0x70]
        mfFalloffRadiusSqr: Annotated[float, Field(c_float, 0x90)]

    maGravityPoints: Annotated[tuple[cTkGravityPoint, ...], Field(cTkGravityPoint * 0x10, 0x0)]
    miNumPlanetGravityPoints: Annotated[int, Field(c_uint32, 0x340)]
    miNumGravityPoints: Annotated[int, Field(c_uint32, 0x380)]

    @function_hook("40 53 48 83 EC ? 48 8B D9 E8 ? ? ? ? 33 C0 89 83")
    def Construct(self, this: "c_arg_p[cTkDynamicGravityControl]"): ...

    @function_hook("48 89 5C 24 ? 57 48 83 EC ? 0F 29 74 24 ? 48 8D 41")
    def cTkDynamicGravityControl(self, this: "c_arg_p[cTkDynamicGravityControl]"): ...

    @function_hook("48 8B C4 48 89 58 ? 48 89 68 ? 48 89 70 ? 57 48 83 EC ? 0F 28 05")
    def GetGravity(
        self,
        this: "c_arg_p[cTkDynamicGravityControl]",
        result: c_uint64,
        lPos: c_arg_p[basic.cTkBigPos],
        a4: Annotated[int, c_uint32],
    ) -> Annotated[int, c_uint64]: ...

    @function_hook("48 63 81 ? ? ? ? 4C 8B C9 85 C0")
    def UpdateGravityPoint(
        self,
        this: "c_arg_p[cTkDynamicGravityControl]",
        lCentre: c_arg_p[basic.cTkBigPos],
        lfRadius: Annotated[float, c_float],
        lfNewStrength: Annotated[float, c_float],
    ): ...


class cTkTextureBase(PartialStruct):
    meType: Annotated[int, Field(c_uint8, 0x0)]  # eTkTextureType - 8bit enum
    # This has a somewhat complex mapping to the dds header format.
    # It will be partially described here:
    # 42 -> DXGI_FORMAT_BC7_UNORM (98)
    # 43 -> DXT1
    meFormat: Annotated[int, Field(c_ubyte, 0x1)]
    miWidth: Annotated[int, Field(c_int32, 0x10)]
    miHeight: Annotated[int, Field(c_int32, 0x14)]
    miDepth: Annotated[int, Field(c_int32, 0x14)]
    miNumMips: Annotated[int, Field(c_uint16, 0x1C)]
    miAnisotropy: Annotated[int, Field(c_uint16, 0x1E)]
    miDataSize: Annotated[int, Field(c_int32, 0x20)]
    miMemorySize: Annotated[int, Field(c_int32, 0x24)]

    @static_function_hook("0F B6 C1 45 8B D0")
    @staticmethod
    def CalculateTextureSize(
        leFormat: Annotated[int, c_uint8],
        liWidth: Annotated[int, c_int32],
        liHeight: Annotated[int, c_int32],
        liDepth: Annotated[int, c_int32],
    ) -> Annotated[int, c_uint64]: ...


class cTkTexture(cTkTextureBase):
    miUltraMips: Annotated[int, Field(c_uint16, 0x20)]

    @function_hook("48 89 5C 24 ? 48 89 74 24 ? 57 48 83 EC ? 48 8B FA 48 8B F1 33 D2 48 8D 0D")
    def CopyPixelDataToBuffer(
        self,
        this: "c_arg_p[cTkTexture]",
        lpBuffer: c_void_p,
        lbCompressed: Annotated[bool, c_bool],
        liMipLevel: Annotated[int, c_uint32],
        liCubeFace: Annotated[int, c_uint32],
    ): ...

    @function_hook("48 8B C4 44 89 48 ? 44 89 40 ? 88 50 ? 48 89 48")
    def CreateEmptyTexture(
        self,
        this: "c_arg_p[cTkTexture]",
        leType: Annotated[int, c_uint8],  # eTkTextureType
        liWidth: Annotated[int, c_uint32],
        liHeight: Annotated[int, c_uint32],
        liDepth: Annotated[int, c_uint32],
        liFormat: Annotated[int, c_char],
        liNumMipLevels: Annotated[int, c_uint32],
        leTextureAddressMode: Annotated[
            nmse.cTkMaterialSampler.eTextureAddressModeEnum,
            c_enum32[nmse.cTkMaterialSampler.eTextureAddressModeEnum],
        ],
        leTextureFilterMode: Annotated[
            nmse.cTkMaterialSampler.eTextureFilterModeEnum,
            c_enum32[nmse.cTkMaterialSampler.eTextureFilterModeEnum],
        ],
        liAnisotropy: Annotated[int, c_uint32],
        lbIsSrgb: Annotated[bool, c_bool],
        lbCommit: Annotated[bool, c_bool],
        lbIsPartiallyResident: Annotated[bool, c_bool],
        lbEvictAllEvictable: Annotated[bool, c_bool],
        lbAllowUnorderedAccess: Annotated[bool, c_bool],
    ): ...


class Engine:
    @static_function_hook(
        "44 8B C1 4C 8B D2 41 C1 E8 ? 45 85 C0 74 ? 8B C1 25 ? ? ? ? 3D ? ? ? ? 74 ? 4C 8B 0D ? ? ? ? 8B D1"
    )
    @staticmethod
    def ShiftAllTransformsForNode(node: basic.TkHandle, lShift: c_arg_p[basic.Vector3f]): ...

    @static_function_hook("40 56 48 83 EC ? 44 8B C1 48 8B F2 41 C1 E8 ? 45 85 C0 0F 84 ? ? ? ? 8B C1")
    @staticmethod
    def GetNodeAbsoluteTransMatrix(
        node: basic.TkHandle,
        absMat: c_arg_p[basic.cTkMatrix34],
    ): ...

    @static_function_hook("4C 89 4C 24 ? 48 89 4C 24 ? 41 57")
    @staticmethod
    def SetUniformArrayDefaultMultipleShaders(
        laShaderRes: c_uint64,
        liNumShaders: c_int32,
        name: Annotated[str, c_char_p],
        lpafData: c_uint64,  # float *
        liNumVectors: c_int32,
    ) -> Annotated[int, c_int64]: ...

    @static_function_hook(
        "48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 41 56 48 83 EC ? 4D 63 F1 49 8B F8"
    )
    @staticmethod
    def SetMaterialUniformArray(
        materialRes: c_uint64,  # TkStrongType<int,TkStrongTypeIDs::TkResHandleID>
        name: Annotated[str, c_char_p],
        lpafData: c_uint64,  # float *
        liNumVectors: c_int32,
    ): ...

    @static_function_hook("48 83 EC ? FF CA 83 FA ? 0F 87")
    @staticmethod
    def SetOption(leParam: c_int32, lfValue: Annotated[float, c_float]) -> c_char: ...

    @static_function_hook(
        "4C 8B DC 49 89 5B ? 49 89 6B ? 49 89 73 ? 57 41 56 41 57 48 81 EC ? ? ? ? 48 8B BC 24"
    )
    @staticmethod
    def AddResource(
        result: c_arg_p[cTkSmartResHandle],
        liType: c_int32,
        lpcName: Annotated[str, c_char_p],
        liFlags: c_uint32,
        lAlternateMaterialId: c_arg_p[cTkResourceDescriptor],
        unknown: c_uint64,
    ) -> Annotated[int, c_uint64]:  # cTkSmartResHandle *
        ...

    @static_function_hook(
        "48 89 5C 24 ? 57 48 81 EC ? ? ? ? 44 8B D2 48 8B D9 41 C1 EA ? 45 85 D2 0F 84 ? ? ? ? 44 8B CA 41 "
        "81 E1 ? ? ? ? 41 81 F9 ? ? ? ? 0F 84 ? ? ? ? 8B CA 48 8B 15 ? ? ? ? 81 E1 ? ? ? ? 48 8B 82 ? ? ? ? "
        "48 63 0C 88 48 8B 82 ? ? ? ? 48 8B 3C C8 48 85 FF 74 ? 8B 4F ? 8B C1 25 ? ? ? ? 41 3B C1 75 ? C1 E9 "
        "? 41 3B CA 75 ? 4C 8B CF 48 8D 4C 24 ? B2 ? E8 ? ? ? ? 48 8B 0D ? ? ? ? 48 8D 05 ? ? ? ? 4C 8D 4C "
        "24 ? 48 89 44 24 ? 41 B0 ? 48 89 7C 24 ? 48 8B D3 E8 ? ? ? ? 48 8D 4C 24 ? E8 ? ? ? ? EB ? C7 03 ? "
        "? ? ? 48 8B C3 48 8B 9C 24 ? ? ? ? 48 81 C4 ? ? ? ? 5F C3 CC CC CC CC CC CC CC CC CC CC CC 48 89 5C "
        "24 ? 57"
    )
    @staticmethod
    def AddGroupNode(
        result: c_arg_p[basic.TkHandle], parent: basic.TkHandle, name: Annotated[str, c_char_p]
    ) -> Annotated[int, c_uint64]: ...

    @static_function_hook("40 55 48 8D 6C 24 ? 48 81 EC ? ? ? ? 80 3D ? ? ? ? ? 74")
    def Initialise() -> c_char: ...

    @static_function_hook("48 89 5C 24 ? 48 89 7C 24 ? 44 8B D2")
    @staticmethod
    def GetModelNode(
        result: c_arg_p[basic.TkHandle],
        node: basic.TkHandle,
    ) -> Annotated[int, c_uint64]:  # TkHandle *
        ...

    @static_function_hook(
        "48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 48 83 EC ? 44 8B CA 49 63 D8 41 C1 E9 ? 48 8B F1 45 85 "
        "C9 0F 84 ? ? ? ? 44 8B C2 41 81 E0 ? ? ? ? 41 81 F8 ? ? ? ? 0F 84 ? ? ? ? 8B CA 48 8B 15 ? ? ? ? 81 "
        "E1 ? ? ? ? 48 8B 82 ? ? ? ? 48 63 0C 88 48 8B 82 ? ? ? ? 48 8B 2C C8 48 85 ED 0F 84 ? ? ? ? 8B 4D ? "
        "8B C1 25 ? ? ? ? 41 3B C0 75"
    )
    @staticmethod
    def AddNodes(
        result: c_arg_p[basic.TkHandle],
        parent: basic.TkHandle,
        sceneGraphRes: Annotated[int, c_int32],  # TkStrongType<int,TkStrongTypeIDs::TkResHandleID>
    ) -> Annotated[int, c_uint64]:  # TkHandle *
        ...

    @static_function_hook("44 8B D2 4C 8B C1 41 C1 EA")
    @staticmethod
    def GetResourceHandleForNode(
        result: c_arg_p[c_int32],  # TkStrongType<int,TkStrongTypeIDs::TkResHandleID> *
        lNode: basic.TkHandle,
    ) -> Annotated[int, c_uint64]:  # TkStrongType<int,TkStrongTypeIDs::TkResHandleID> *
        ...

    @static_function_hook("40 53 48 83 EC ? 4C 8B 0D ? ? ? ? 33 DB")
    @staticmethod
    def GetTexture(
        targetRes: Annotated[int, c_int32],  # TkStrongType<int,TkStrongTypeIDs::TkResHandleID>
    ) -> Annotated[int, c_uint64]:  # typed as "char *", but is actually cTkTexture *
        ...

    @static_function_hook(
        "8B D1 C1 EA ? 85 D2 74 ? 8B C1 25 ? ? ? ? 3D ? ? ? ? 74 ? 4C 8B 05 ? ? ? ? 81 E1 ? ? ? ? 49 8B 80 ? "
        "? ? ? 4C 63 0C 88 41 83 F9 ? 74 ? 49 8B 80 ? ? ? ? 0F BF 0C 48 3B D1 75 ? 49 8B 40 ? 4B 8D 0C 89 8B "
        "04 88"
    )
    @staticmethod
    def GetNodeNumChildren(node: basic.TkHandle) -> Annotated[int, c_int32]: ...

    @static_function_hook(
        "44 8B C1 41 C1 E8 ? 45 85 C0 74 ? 44 8B C9 41 81 E1 ? ? ? ? 41 81 F9 ? ? ? ? 74 ? 48 8B 15 ? ? ? ? "
        "81 E1 ? ? ? ? 48 8B 82 ? ? ? ? 48 63 0C 88 48 8B 82 ? ? ? ? 48 8B 14 C8 48 85 D2 74 ? 8B 4A ? 8B C1 "
        "25 ? ? ? ? 41 3B C1 75 ? C1 E9 ? 41 3B C8 75 ? 48 8B 42 ? 48 85 C0"
    )
    @staticmethod
    def GetNodeName(node: basic.TkHandle) -> Annotated[str, c_char_p]: ...

    @static_function_hook(
        "40 53 48 83 EC ? 8B DA 85 C9 74 ? 4C 8B 0D ? ? ? ? 8D 41 ? 41 3B 41 ? 73 ? 49 8B 41 ? 4C 63 C1 4A "
        "8B 44 C0 ? 48 85 C0 74 ? 80 B8 ? ? ? ? ? 74 ? 4C 8B 80 ? ? ? ? 49 8B C9 8B 50 ? E8 ? ? ? ? EB ? 33 "
        "C0 48 85 C0 74 ? 83 78 ? ? 75 ? 8B 90"
    )
    @staticmethod
    def GetRenderBufferTexture(
        targetRes: Annotated[int, c_int32],
        liIndex: c_uint32,
    ) -> Annotated[int, c_uint64]:  # cTkTexture *
        ...

    @static_function_hook("44 8B CA 4C 8B C1 41 C1 E9")
    @staticmethod
    def GetNodeParent(
        result: c_arg_p[basic.TkHandle], node: basic.TkHandle
    ) -> Annotated[int, c_uint64]:  # TkHandle *
        ...

    @static_function_hook(
        "4C 8B C1 8B CA C1 E9 ? 85 C9 0F 84 ? ? ? ? 8B C2 25 ? ? ? ? 3D ? ? ? ? 74 ? 4C 8B 0D ? ? ? ? 81 "
        "E2 ? ? ? ? 49 8B 81 ? ? ? ? 4C 63 14 90 41 83 FA ? 74 ? 4D 8B 99 ? ? ? ? 41 0F BF 04 53 3B C8 "
        "75"
    )
    @staticmethod
    def GetNodeFirstChild(
        result: c_arg_p[basic.TkHandle], node: basic.TkHandle
    ) -> Annotated[int, c_uint64]:  # TkHandle *
        ...

    @static_function_hook(
        "48 89 5C 24 ? 4C 8B C1 8B CA C1 E9 ? 85 C9 0F 84 ? ? ? ? 8B C2 25 ? ? ? ? 3D ? ? ? ? 0F 84 "
        "? ? ? ? 4C 8B 0D ? ? ? ? 81 E2 ? ? ? ? 49 8B 99"
    )
    @staticmethod
    def GetNodeNextSibling(
        result: c_arg_p[basic.TkHandle],
        node: basic.TkHandle,
    ) -> Annotated[int, c_uint64]:  # TkHandle *
        ...

    @static_function_hook(
        "8B D1 C1 EA ? 85 D2 74 ? 8B C1 25 ? ? ? ? 3D ? ? ? ? 74 ? 4C 8B 05 ? ? ? ? 81 E1 ? ? ? ? 49 8B "
        "80 ? ? ? ? 4C 63 0C 88 41 83 F9 ? 74 ? 49 8B 80 ? ? ? ? 0F BF 0C 48 3B D1 75 ? 49 8B 80 ? ? ? ? "
        "41 0F B6 04 01 24 01"
    )
    @staticmethod
    def GetNodeActivation(node: basic.TkHandle) -> Annotated[bool, c_bool]: ...

    @static_function_hook(
        "44 8B C1 41 C1 E8 ? 45 85 C0 74 ? 8B C1 25 ? ? ? ? 3D ? ? ? ? 74 ? 4C 8B 0D ? ? ? ? 81 E1 ? ? ? ?"
    )
    @staticmethod
    def SetNodeActivation(node: basic.TkHandle, lbActive: c_bool): ...

    @static_function_hook("48 89 5C 24 ? 55 56 57 48 83 EC ? 4C 8B 0D")
    @staticmethod
    def SetMaterialSampler(
        materialRes: Annotated[int, c_int32],
        name: Annotated[str, c_char_p],
        texRes: Annotated[int, c_int32],
    ) -> Annotated[bool, c_bool]: ...


class cEgResource(cTkResource):
    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 56 48 83 EC ? 48 8B 01 41 8B F0")
    def Load(
        self,
        this: "c_arg_p[cEgResource]",
        lpacData: Annotated[str, c_char_p],
        liSize: Annotated[int, c_int32],
    ) -> c_char: ...


class cEgTextureResource(cEgResource):
    meTextureType: Annotated[int, Field(c_ubyte, 0x1E4)]  # eTkTextureType - 8bit enum
    meTextureFormat: Annotated[int, Field(c_ubyte, 0x1E5)]  # Technically an array of 2 bytes...
    mbIsSRGB: Annotated[bool, Field(c_bool, 0x1F8)]
    mbHasMipMaps: Annotated[bool, Field(c_bool, 0x1F9)]
    mTexture: Annotated[cTkTexture, 0x200]

    @function_hook("40 53 57 41 57 48 81 EC ? ? ? ? 45 8B F8")
    def Load(
        self,
        this: "c_arg_p[cEgTextureResource]",
        lpacData: Annotated[str, c_char_p],
        liSize: Annotated[int, c_int32],
    ) -> c_char: ...

    @function_hook("44 89 4C 24 ? 4C 89 44 24 ? 48 89 54 24 ? 55 56 57 48 8D 6C 24")
    def LoadFromDds(
        self,
        this: "c_arg_p[cEgTextureResource]",
        lpcHeader: c_uint64,  # Pointer to the 0x80 byte dds header.
        lpPixelData: c_uint64,  # Pointer to the rest of the dds data.
        liStartMip: Annotated[int, c_int32],
        liSkippedSize: Annotated[int, c_int32],
        liPixelDataSize: Annotated[int, c_uint32],
        lpPackedAverageColor: c_arg_p[c_uint32],
        liSelectMip: Annotated[int, c_int32],
        liSelectMipCount: Annotated[int, c_int32],
    ) -> Annotated[bool, c_bool]: ...


class cEgCodeResource(cEgResource):
    @function_hook(
        "48 89 5C 24 ? 48 89 4C 24 ? 55 56 57 41 54 41 55 41 56 41 57 48 8D AC 24 ? ? ? ? 48 81 EC ? ? ? ? "
        "49 63 F8"
    )
    def Load(
        self,
        this: "c_arg_p[cEgCodeResource]",
        lpacData: Annotated[str, c_char_p],
        liSize: Annotated[int, c_int32],
    ) -> c_char: ...


class GeometryStreaming:
    class cEgGeometryStreamer(PartialStruct):
        _mpGeometry: Annotated[int, Field(c_uint64, 0x10)]  # cEgGeometryResource*
        miNumMeshes: Annotated[int, Field(c_int32, 0x18)]
        maMeshNames: Annotated[basic.TkStd.tk_vector[basic.cTkFixedString0x80], 0x28]
        maMeshNameHashes: Annotated[basic.TkStd.tk_vector[c_uint64], 0x40]
        mabIsMeshProcedural: Annotated[basic.TkStd.tk_vector[c_bool], 0xA0]

        @property
        def mpGeometry(self):
            if self._mpGeometry:
                return cEgGeometryResource.from_address(self._mpGeometry)

        class cBufferData(PartialStruct):
            _total_size_ = 0x28

            mu64NameHash: Annotated[int, Field(c_uint64, 0x0)]
            # For the following 2 tuples, the element 0 is for non-double buffered meshes, and element 1 is
            # for double buffered meshes.
            mauVertexBufferHandle: Annotated[tuple[int, int], Field(c_uint32 * 2, 0x8)]
            mauIndexBufferHandle: Annotated[tuple[int, int], Field(c_uint32 * 2, 0x10)]
            meState: Annotated[int, Field(c_uint8, 0x24)]
            mb16bitIndices: Annotated[bool, Field(c_bool, 0x25)]

        @function_hook("48 89 6C 24 ? 48 89 74 24 ? 57 48 83 EC ? 83 79 ? ? 41 0F B6 E8")
        def GetVertexBufferByIndex(
            self,
            this: "c_arg_p[GeometryStreaming.cEgGeometryStreamer]",
            liIndex: Annotated[int, c_int32],
            a3: Annotated[bool, c_bool],
        ) -> Annotated[int, c_int64]: ...

        @function_hook("48 83 EC ? 8B 41 ? 4C 8B DA 48 85 C0")
        def FindVertexBufferIndexByHash(
            self,
            this: "c_arg_p[GeometryStreaming.cEgGeometryStreamer]",
            liHash: Annotated[int, c_int64],
        ) -> Annotated[int, c_int64]: ...

        @function_hook("40 55 53 56 57 41 54 41 57 48 8D AC 24 ? ? ? ? 48 81 EC ? ? ? ? 4C 8B FA")
        def RequestStream(
            self,
            this: "c_arg_p[GeometryStreaming.cEgGeometryStreamer]",
            lpDescriptor: c_arg_p[cTkResourceDescriptor],
        ): ...

        @static_function_hook("4C 8B DC 49 89 4B ? 55 57 41 57 48 81 EC ? ? ? ? 48 8B 29")
        @staticmethod
        def OnBufferLoadFinish(lpData: c_void_p): ...

        # Found in GeometryStreaming::cEgGeometryStreamer::Prepare
        mauIndexBufferOffsets: Annotated[basic.TkStd.tk_vector[c_int32], 0x100]
        mauVertexBufferOffsets: Annotated[basic.TkStd.tk_vector[c_int32], 0x110]
        mauIndexBufferSizes: Annotated[basic.TkStd.tk_vector[c_int32], 0x120]
        mauVertexBufferSizes: Annotated[basic.TkStd.tk_vector[c_int32], 0x130]
        mauVertexPositionBufferOffsets: Annotated[basic.TkStd.tk_vector[c_int32], 0x140]
        mauVertexPositionBufferSizes: Annotated[basic.TkStd.tk_vector[c_int32], 0x150]
        mBufferLookup: Annotated[basic.TkStd.tk_vector[cBufferData], 0x160]

    class cEgStreamRequests(Structure):
        @function_hook("40 56 48 83 EC ? 83 79 ? ? 48 8B F1 0F 29 74 24")
        def ProcessOnlyStreamRequests(
            self,
            this: "c_arg_p[GeometryStreaming.cEgStreamRequests]",
            lfTimeout: Annotated[float, c_double],
        ): ...


class cTkBuffer(PartialStruct):
    _total_size_ = 0x30
    muSize: Annotated[int, Field(c_uint32, 0x0)]
    mpD3D12Resource: Annotated[_Pointer[vulkan.VkBuffer_T], 0x8]
    # 00000010     TkDeviceMemory mpDeviceMemory;
    mpBufferData: Annotated[c_void_p, 0x28]


class cTkGraphicsAPI(Structure):
    @static_function_hook("48 89 5C 24 ? 57 48 83 EC ? 48 8B FA 48 8B D9 4D 85 C0")
    @staticmethod
    def GetVertexBufferData(
        lpVertexBuffer: c_arg_p[cTkBuffer],
        lpVertexData: c_void_p,
        lpiVertexBufferSize: c_arg_p[c_uint32],
    ): ...

    # The following 2 functions can be found above the string "ImposterGenIndirectionData"

    @static_function_hook("48 8B C4 4C 89 48 ? 4C 89 40 ? 48 89 50 ? 48 89 48 ? 55 53 48 8D 68")
    @staticmethod
    def createVertexBuffer(
        lpVertexBuffer: c_uint64,  # c_arg_p[c_arg_p[VkBuffer_T]],
    ):
        """TODO: Finish mapping out the arguments to this function..."""
        ...

    @static_function_hook("48 89 5C 24 ? 55 56 41 54 41 56 41 57 48 83 EC ? 33 DB")
    @staticmethod
    def CreateIndexBuffer(
        lpIndexBuffer: c_uint64,  # c_arg_p[c_arg_p[VkBuffer_T]],
        lMemory: c_uint64,  # TkDeviceMemory *
        lpInitialData: c_void_p,
        liSizeBytes: Annotated[int, c_int32],
        lbMappable: Annotated[bool, c_bool],
        lbPersistent: Annotated[bool, c_bool],
    ) -> Annotated[int, c_uint64]: ...


class cTkVertexLayoutRT(PartialStruct):
    _total_size_ = 0xA0
    miElementCount: Annotated[int, Field(c_int32, 0x0)]
    miStride: Annotated[int, Field(c_int32, 0x4)]
    miHash: Annotated[int, Field(c_int64, 0x8)]
    maElementsBuffer: Annotated[tuple[nmse.cTkVertexElement, ...], Field(nmse.cTkVertexElement * 0xC, 0x10)]


class cEgJoint(PartialStruct):
    mInverseBindMatrix: Annotated[basic.cTkMatrix34, 0x0]


class AnimTransform(PartialStruct):
    _total_size_ = 0x40
    mNodeScale: Annotated[basic.cTkVector3, 0x0]
    mNodeRotationQuat: Annotated[basic.Vector4f, 0x10]  # Actually a quaternion but this is the same.
    mNodeTranslation: Annotated[basic.cTkVector3, 0x20]


class cEgGeometryResource(cEgResource):
    _total_size_ = 0x770

    # Lots of this found in cEgGeometryResource::CloneOriginalVertDataToIndex and other methods
    muIndexCount: Annotated[int, Field(c_uint32, 0x200)]
    muVertexCount: Annotated[int, Field(c_uint32, 0x204)]
    muBvVertexCount: Annotated[int, Field(c_uint32, 0x208)]
    mb16BitIndices: Annotated[bool, Field(c_bool, 0x20C)]
    mbUnknown0x20D: Annotated[bool, Field(c_bool, 0x20D)]  # Looks related to cTkGeometryData.ProcGenNodeNames
    # Looks like if the above is False (the default), then maybe cTkGeometryData.ProcGenNodeNames is written
    # to this + 0x350?
    mpIndexData: Annotated[c_void_p, 0x210]
    mpaVertPositionData: Annotated[basic.TkStd.tk_vector[_Pointer[basic.Vector3f_compact]], 0x220]
    mpaVertStreams: Annotated[basic.TkStd.tk_vector[c_void_p], 0x298]
    mMeshVertRStart: Annotated[basic.TkStd.tk_vector[c_int32], 0x2F8]  # maybe?
    mJoints: Annotated[basic.TkStd.tk_vector[cEgJoint], 0x350]
    mBindPose: Annotated[basic.TkStd.tk_vector[AnimTransform], 0x360]
    mSkinMatOrder: Annotated[basic.TkStd.tk_vector[c_int32], 0x410]
    mMeshBaseSkinMat: Annotated[basic.TkStd.tk_vector[c_int32], 0x420]
    mVertexLayout: Annotated[cTkVertexLayoutRT, 0x488]
    mPositionVertexLayout: Annotated[cTkVertexLayoutRT, 0x528]
    mStreamManager: Annotated[GeometryStreaming.cEgGeometryStreamer, 0x5D8]

    @function_hook(
        "48 8B C4 48 89 58 ? 48 89 68 ? 48 89 70 ? 48 89 78 ? 41 54 41 56 41 57 48 81 EC ? ? ? ? 49 8B E9"
    )
    def cEgGeometryResource(
        self,
        this: "c_arg_p[cEgGeometryResource]",
        lsName: c_arg_p[basic.cTkFixedString0x100],
        liFlags: Annotated[int, c_int32],
        lpResourceDescriptor: c_arg_p[cTkResourceDescriptor],
    ): ...

    @function_hook(
        "40 53 56 48 83 EC ? 65 48 8B 04 25 ? ? ? ? 48 8B DA 48 89 6C 24 ? 48 8B F1 4C 89 64 24 ? 4C 89 74 "
        "24 ? 45 8B F0 48 8B 28 4C 89 7C 24 ? 41 BF ? ? ? ? 41 80 3C 2F ? 75 ? E8 ? ? ? ? 83 3D ? ? ? ? ? 41 "
        "BC ? ? ? ? 48 89 7C 24 ? 41 8B 04 2C 89 44 24 ? 7E ? 48 8B 05 ? ? ? ? 48 63 48 ? 48 8B 05 ? ? ? ? "
        "48 8D 3C CD ? ? ? ? 48 83 3C 07 ? 74 ? 41 80 3C 2F ? 75 ? E8 ? ? ? ? 48 8B 05 ? ? ? ? 41 C7 04 2C ? "
        "? ? ? 48 8B 04 07 48 89 05 ? ? ? ? EB ? 48 C7 05 ? ? ? ? ? ? ? ? 45 8B C6 48 8B D3 48 8B CE E8 ? ? "
        "? ? 4C 8B 7C 24 ? 4C 8B 74 24 ? 4C 8B 64 24 ? 48 8B 7C 24 ? 48 8B 6C 24 ? 84 C0 74 ? 48 B8 ? ? ? ? "
        "? ? ? ? 48 39 03 75 ? B8 ? ? ? ? 66 39 43 ? 75 ? 48 8D 56 ? 45 33 C0 48 8D 4B ? E8 ? ? ? ? 48 8D 53"
    )
    def Load(
        self,
        this: "c_arg_p[cEgGeometryResource]",
        lpacData: Annotated[str, c_char_p],
        liSize: Annotated[int, c_int32],
    ) -> c_char: ...

    @function_hook("48 89 54 24 ? 55 57 41 57 48 8D AC 24 ? ? ? ? 48 81 EC")
    def CreateVertexInfoForHash(
        self,
        this: "c_arg_p[cEgGeometryResource]",
        luHash: c_arg_p[basic.cTkVector3],  # Not *technically* the type, I think because the hash is long.
    ): ...

    @function_hook("40 53 48 83 EC ? 83 B9 ? ? ? ? ? 48 8B D9 0F 8F")
    def CloneOriginalVertDataToIndex(
        self,
        this: "c_arg_p[cEgGeometryResource]",
        liIndex: Annotated[int, c_int32],
    ): ...

    @function_hook("48 89 5C 24 ? 55 56 57 41 54 41 56 48 81 EC ? ? ? ? 48 8B DA")
    def CloneInternal(self, this: "c_arg_p[cEgGeometryResource]", lpRhsRes: c_arg_p[cTkResource]): ...

    @function_hook("40 55 56 57 41 56 48 8D 6C 24 ? 48 81 EC ? ? ? ? 44 8B 82")
    def ParseData(
        self,
        this: "c_arg_p[cEgGeometryResource]",
        lData: c_arg_p[nmse.cTkGeometryData],
    ) -> Annotated[bool, c_bool]: ...


class cTkResourceManager(PartialStruct):
    _total_size_ = 0x210
    mResources: Annotated[basic.TkStd.tk_vector[_Pointer[cTkResource]], 0x58]

    @function_hook(
        "48 89 5C 24 ? 44 89 44 24 ? 55 56 57 41 54 41 55 41 56 41 57 48 8D AC 24 ? ? ? ? 48 81 EC ? ? ? ? "
        "48 8D B9"
    )
    def AddResource(
        self,
        this: "c_arg_p[cTkResourceManager]",
        result: c_arg_p[cTkSmartResHandle],
        liType: Annotated[enums.ResourceTypes, c_enum32[enums.ResourceTypes]],
        lsName: Annotated[str, c_char_p],
        lxFlags: c_uint32,
        lbUserCall: Annotated[bool, c_bool],
        lpResourceDescriptor: c_arg_p[cTkResourceDescriptor],
        unknown: c_uint64,
    ) -> Annotated[int, c_uint64]:  # cTkSmartResHandle *
        ...

    @function_hook("4C 89 4C 24 ? 89 54 24 ? 53 55 48 81 EC")
    def FindResourceA(
        self,
        this: "c_arg_p[cTkResourceManager]",
        liType: Annotated[enums.ResourceTypes, c_enum32[enums.ResourceTypes]],
        lsName: Annotated[str, c_char_p],
        lpResourceDescriptor: c_arg_p[cTkResourceDescriptor],
        a5: c_uint32,
        lbIgnoreDefaultFallback: Annotated[bool, c_bool],
        lbIgnoreKilled: Annotated[bool, c_bool],
        a8: Annotated[bool, c_bool],
    ) -> Annotated[int, c_uint64]:  # cTkSmartResHandle *
        ...

    @function_hook("4C 89 44 24 ? 89 54 24 ? 53 55 56 57")
    def GetDefaultResource(
        self,
        this: "c_arg_p[cTkResourceManager]",
        liType: Annotated[int, c_int32],
        liFlags: Annotated[int, c_int32],
    ) -> Annotated[int, c_uint64]: ...  # cTkResource*


class cGcRewardManager(Structure):
    @function_hook(
        "48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 41 56 41 57 48 83 EC ? 48 8B 3D ? ? ? ? 48 8B F1"
    )
    def GiveGenericReward(
        self,
        this: "c_arg_p[cGcRewardManager]",
        lRewardID: c_arg_p[basic.cTkFixedString[0x10]],
        lMissionID: c_arg_p[basic.cTkFixedString[0x10]],
        lSeed: c_arg_p[basic.cTkSeed],
        lbPeek: Annotated[bool, c_bool],
        lbForceShowMessage: Annotated[bool, c_bool],
        liOutMultiProductCount: c_uint64,
        lbForceSilent: Annotated[bool, c_bool],
        lInventoryChoiceOverride: c_int32,
        lbUseMiningModifier: Annotated[bool, c_bool],
    ) -> Annotated[int, c_uint64]: ...


class cGcAlienPuzzleEntry(PartialStruct):
    Id: Annotated[str, Field(basic.cTkFixedString[0x20], 0x0)]
    Options: Annotated[
        list[cGcAlienPuzzleOption],
        Field(basic.cTkDynamicArray[cGcAlienPuzzleOption], 0xD0),
    ]


class cGcDestructableComponent(PartialStruct):
    # Found at bottom of cGcDestructableComponent::Destroy
    mbDestroyed: Annotated[bool, Field(c_bool, 0x154)]
    mpBuilding: Annotated[_Pointer[cGcBuilding], 0x1B8]

    @function_hook("4C 89 44 24 ? 48 89 4C 24 ? 55 53 57 41 55")
    def Destroy(
        self,
        this: "c_arg_p[cGcDestructableComponent]",
        leDestroyedBy: c_uint32,  # eDestroyedBy
        lDestroyedByPlayerId: c_uint64,  # const cTkUserIdBase<cTkFixedString<64,char> > *
    ): ...


class cTkInputPort(PartialStruct):
    mButtons: Annotated[
        basic.cTkBitArray[c_uint64, 512],
        Field(basic.cTkBitArray[c_uint64, 512], 0x108),
    ]
    mButtonsPrev: Annotated[
        basic.cTkBitArray[c_uint64, 512],
        Field(basic.cTkBitArray[c_uint64, 512], 0x148),
    ]

    @function_hook("40 57 48 83 EC ? 48 83 79 ? ? 44 8B CA")
    def SetButton(
        self,
        this: "c_arg_p[cTkInputPort]",
        leIndex: c_int32,
    ): ...

    @function_hook("48 89 5C 24 ? 48 89 74 24 ? 57 48 83 EC ? 41 8B D8 8B FA 48 8B F1 45 84 C9")
    def GetButton(
        self,
        this: "c_arg_p[cTkInputPort]",
        leIndex: c_int32,
        leValidation: c_int32,
        lbDebugOnly: Annotated[bool, c_bool],
    ) -> c_uint8: ...


class cGcBinoculars(PartialStruct):
    # This and mpBinocularInfoGui found in cGcBinoculars::UpdateScanBarProgress
    mfScanProgress: Annotated[float, Field(c_float, 0x24)]
    # Found in cGcBinoculars::SetMarker at the top
    mMarkerModel: Annotated[basic.TkHandle, 0x7B0]
    mpBinocularInfoGui: Annotated[_Pointer[cGcNGui], 0x800]

    @function_hook(
        "48 8B C4 55 56 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 80 3D ? ? ? ? ? 48 8B F1 0F 84 ? ? ? ? 4C 89 70"
    )
    def SetMarker(self, this: "c_arg_p[cGcBinoculars]"): ...

    @function_hook("40 53 48 81 EC ? ? ? ? 48 8B 05 ? ? ? ? 48 8D 54 24")
    def GetRange(self, this: "c_arg_p[cGcBinoculars]") -> Annotated[float, c_float]: ...

    @function_hook("48 8B C4 55 57 41 54 41 56 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 48 89 58")
    def UpdateTarget(self, this: "c_arg_p[cGcBinoculars]", lfTimeStep: Annotated[float, c_float]): ...

    @function_hook("40 53 48 83 EC ? 48 8B 91 ? ? ? ? 48 8B D9 F3 0F 11 49")
    def UpdateScanBarProgress(
        self, this: "c_arg_p[cGcBinoculars]", lfScanProgress: Annotated[float, c_float]
    ):
        """Called each frame while scanning to set the cGcBinoculars.mfScanProgress from the lfScanProgress
        argument of this function."""
        ...

    @function_hook("48 8B C4 55 53 57 41 56 41 57 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 44 0F 29 48")
    def UpdateRayCasts(
        self,
        this: "c_arg_p[cGcBinoculars]",
        lTargetInfo: c_uint64,  # cTkContactPoint *
    ): ...

    @function_hook("48 8B C4 4C 89 48 ? 44 89 40 ? 48 89 48")
    def PopulateDiscoveryInfo(
        self,
        this: "c_arg_p[cGcBinoculars]",
        lDiscoveryInfo: c_uint64,  # DiscoveryResolver::DiscoveryInfo *
        lpTargetNode: basic.TkHandle,
        lpTargetAttachment: c_uint64,  # cTkAttachmentPtr
        lbSubmitDiscovery: Annotated[bool, c_bool],
        lbSilent: Annotated[bool, c_bool],
    ): ...


class cTkFSMState(Structure):
    @function_hook(signature="4C 8B 51 ? 4D 8B D8 48 8B 05")
    def StateChange(
        self,
        this: "c_arg_p[cTkFSMState]",
        lNewStateID: c_arg_p[basic.cTkFixedString[0x10]],
        lpUserData: c_void_p,
        lbForceRestart: Annotated[bool, c_bool],
    ): ...


class cGcPositionMarker(Structure):
    @function_hook("48 8B C4 55 57 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 83 39")
    def Render(self, this: "c_arg_p[cGcPositionMarker]", a2: c_uint64, a3: c_bool):
        """a2 and a3 seem unused."""
        ...


class cGcPlayerNotifications(Structure):
    @function_hook("48 8B C4 48 89 58 ? 48 89 70 ? 48 89 78 ? 55 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 44 8B 81")
    def AddTimedMessage(
        self,
        this: "c_arg_p[cGcPlayerNotifications]",
        lsMessage: c_arg_p[basic.cTkFixedString[512]],
        lfDisplayTime: Annotated[float, c_float],
        lColour: c_arg_p[basic.Colour],
        liAudioID: c_uint32,
        lIcon: c_arg_p[cTkSmartResHandle],
        # Note: The following fields have changed since 4.13... Might need to confirm...
        lbShowMessageBackground: Annotated[bool, c_bool],
        lfWaitBeforeDisplayTime: Annotated[float, c_float],
        lbShowIconGlow: Annotated[bool, c_bool],
        a10: Annotated[bool, c_bool],
        a11: Annotated[bool, c_bool],
    ): ...


class sTerrainEditData(_Structure):
    mVoxelType: int
    mShape: int
    mCustom1: int
    mCustom2: int

    _fields_ = [
        ("mVoxelType", c_uint8, 3),
        ("mShape", c_uint8, 1),
        ("mCustom1", c_uint8, 3),
        ("mCustom2", c_uint8, 1),
    ]


class cTkRigidBody(PartialStruct):
    @function_hook(
        "48 89 5C 24 ? 57 48 83 EC ? 41 0F B6 F8 48 8B D9 4C 8B 81 ? ? ? ? 49 83 B8 ? ? ? ? ? 75 ? 48 8B 81 "
        "? ? ? ? 48 85 C0 74 ? 80 08"
    )
    def SetLinearVelocity(
        self,
        this: "c_arg_p[cTkRigidBody]",
        lVelocity: c_arg_p[basic.cTkVector3],
        a3: Annotated[bool, c_bool],
    ): ...

    @function_hook(
        "48 89 5C 24 ? 57 48 83 EC ? 41 0F B6 F8 48 8B D9 4C 8B 81 ? ? ? ? 49 83 B8 ? ? ? ? ? 75 ? 48 8B 81 "
        "? ? ? ? 48 85 C0 0F 84 ? ? ? ? 0F 28 02"
    )
    def SetAngularVelocity(
        self,
        this: "c_arg_p[cTkRigidBody]",
        lAngularVelocity: c_arg_p[basic.cTkVector3],
        a3: Annotated[bool, c_bool],
    ): ...


class cTkPhysicsComponent(PartialStruct):
    # Found in cGcSpaceshipComponent::Update near the top
    mRigidBody: Annotated[cTkRigidBody, 0x2F0]


class cGcTerrainEditorBeam(Structure):
    @function_hook(
        "48 8B C4 48 89 58 ? 48 89 70 ? 48 89 78 ? 55 41 54 41 55 41 56 41 57 48 8D A8 ? ? ? ? 48 81 EC ? ? "
        "? ? 4C 8B F2"
    )
    def Fire(
        self,
        this: "c_arg_p[cGcTerrainEditorBeam]",
        lvTargetPos: c_arg_p[basic.cTkPhysRelVec3],
        lpTargetBody: c_arg_p[cTkRigidBody],
        lpOwnerConcept: c_uint64,  # cGcOwnerConcept *
        leStatType: Annotated[enums.cGcStatsTypes, c_enum32[enums.cGcStatsTypes]],
        lbVehicle: Annotated[bool, c_bool],
    ) -> c_char: ...

    @function_hook("48 89 5C 24 ? 48 89 7C 24 ? 55 48 8D 6C 24 ? 48 81 EC ? ? ? ? 0F 28 05 ? ? ? ? 48 8B D9")
    def StartEffect(self, this: "c_arg_p[cGcTerrainEditorBeam]"): ...

    @function_hook("4C 89 44 24 ? 55 53 56 57 41 54 41 55 41 56 48 8D AC 24 ? ? ? ? 48 81 EC")
    def ApplyTerrainEditStroke(
        self,
        this: "c_arg_p[cGcTerrainEditorBeam]",
        lEditData: sTerrainEditData,
        lImpact: c_uint64,  # cGcProjectileImpact *
    ) -> Annotated[int, c_int64]: ...

    @function_hook("48 8B C4 4C 89 40 ? 48 89 48 ? 55 53 56 57 41 54 41 55 41 56 41 57 48 8D A8")
    def ApplyTerrainEditFlatten(
        self,
        this: "c_arg_p[cGcTerrainEditorBeam]",
        lEditData: sTerrainEditData,
        lImpact: c_uint64,  # cGcProjectileImpact *
    ) -> Annotated[int, c_uint64]: ...


class cGcLocalPlayerCharacterInterface(Structure):
    @function_hook("40 53 48 83 EC 20 48 8B 1D ?? ?? ?? ?? 48 8D 8B ?? ?? ?? 00 E8 ?? ?? ?? 00")
    def IsJetpacking(self, this: "c_arg_p[cGcLocalPlayerCharacterInterface]") -> Annotated[bool, c_bool]: ...


class cGcSpaceshipComponent(PartialStruct):
    class eLanding(IntEnum):
        Inactive = 0x0
        Ground = 0x1
        GroundManeuvre = 0x2
        GroundEjecting = 0x3
        GroundLanded = 0x4
        GroundTakeoff = 0x5
        Outpost = 0x6
        OutpostDocked = 0x7
        OutpostTakeoff = 0x8
        Air = 0x9

    # Found at the bottom of cGcSpaceshipComponent::Update to check whether to call
    # cGcSpaceshipComponent::UpdateControlled
    mpController: Annotated[_Pointer[cGcPlayerController], 0x60C0]
    mbControllerActive: Annotated[bool, Field(c_bool, 0x60C8)]
    mpPhysics: Annotated[_Pointer[cTkPhysicsComponent], 0x6248]
    # Found near the top of cGcSpaceshipComponent::Update
    mfHeight: Annotated[float, Field(c_float, 0x671C)]
    meLandState: Annotated[c_enum32[eLanding], 0x72C8]

    @function_hook("48 89 5C 24 ? 48 89 54 24 ? 57 48 83 EC ? 41 0F B6 F8")
    def Eject(
        self,
        this: "c_arg_p[cGcSpaceshipComponent]",
        lpPlayer: c_arg_p[cGcPlayer],
        lbAnimate: Annotated[bool, c_bool],
        lbForceDuringCommunicator: Annotated[bool, c_bool],
    ): ...

    @function_hook("F3 0F 11 4C 24 ? 55 53 56 41 57")
    def Update(self, this: "c_arg_p[cGcSpaceshipComponent]", lfTimeStep: Annotated[float, c_float]): ...

    @function_hook(
        "F3 0F 11 4C 24 ? 55 53 56 57 41 54 41 55 41 56 41 57 48 8D AC 24 ? ? ? ? B8 ? ? ? ? E8 ? ? ? ? 48 "
        "2B E0 4C 8B A9"
    )
    def UpdateControlled(
        self,
        this: "c_arg_p[cGcSpaceshipComponent]",
        lfTimeStep: Annotated[float, c_float],
    ): ...

    @function_hook("40 53 48 83 EC ? 48 8B 89 ? ? ? ? 48 8B DA 48 83 C1")
    def GetVelocity(
        self,
        this: "c_arg_p[cGcSpaceshipComponent]",
        result: c_arg_p[basic.cTkVector3],
    ) -> Annotated[int, c_uint64]:  # cTkVector3 *
        ...


class cGcSpaceshipWeapons(PartialStruct):
    # These can be found in cGcSpaceshipWeapons::GetHeatFactor and cGcSpaceshipWeapons::GetOverheatProgress
    # This enum corresponds to the element in the following 3 arrays by index.
    meWeaponMode: Annotated[c_enum32[enums.cGcShipWeapons], 0xA4]
    mafWeaponHeat: Annotated[list[float], Field(c_float * 7, 0x5FA4)]
    mafWeaponOverheatTimer: Annotated[list[float], Field(c_float * 7, 0x5FC0)]
    mabWeaponOverheated: Annotated[list[bool], Field(c_bool * 7, 0x5FDC)]

    @function_hook("48 63 81 ?? ?? 00 00 80 BC 08 ?? ?? 00 00 00 74 12")
    def GetOverheatProgress(self, this: "c_arg_p[cGcSpaceshipWeapons]") -> Annotated[float, c_float]: ...

    @function_hook("48 8B C4 48 89 70 ? 57 48 81 EC ? ? ? ? 83 79")
    def GetAverageBarrelPos(
        self,
        this: "c_arg_p[cGcSpaceshipWeapons]",
        result: c_arg_p[basic.cTkPhysRelVec3],
    ) -> Annotated[int, c_uint64]:  # cTkPhysRelVec3 *
        ...

    @function_hook(
        "40 53 48 83 EC ? 48 8B 51 ? 48 8B D9 0F BF 0D ? ? ? ? 48 8B 52 ? E8 ? ? ? ? 48 85 C0 0F 84"
    )
    def GetCurrentShootPoints(
        self,
        this: "c_arg_p[cGcSpaceshipWeapons]",
    ) -> Annotated[int, c_uint64]:  # cGcShootPoint *
        ...

    @function_hook("48 63 81 ? ? ? ? F3 0F 10 84 81")
    def GetHeatFactor(self, this: "c_arg_p[cGcSpaceshipWeapons]") -> Annotated[float, c_float]: ...


class cGcPlayerCharacterComponent(PartialStruct):
    # Found right at the top of cGcPlayerCharacterComponent::Update
    mbClonedJetpackMaterials: Annotated[bool, Field(c_bool, 0xCF0)]

    @function_hook("48 8B C4 48 89 58 ? 55 56 57 48 8D 68 ? 48 81 EC ? ? ? ? 4C 89 70")
    def SetDeathState(self, this: c_uint64): ...

    @function_hook("40 55 53 57 41 57 48 8D AC 24")
    def Update(
        self,
        this: "c_arg_p[cGcPlayerCharacterComponent]",
        lfTimeStep: Annotated[float, c_float],
    ): ...


class cTkNGuiTextEditState(Structure):
    @function_hook(
        "48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 41 56 48 83 EC ? 48 8B 99 ? ? ? ? 48 8B F1"
    )
    def OnPaste(
        self, this: "c_arg_p[cTkNGuiTextEditState]", lpacText: c_char_p, liLength: Annotated[int, c_int64]
    ): ...


class cGcTextChatInput(PartialStruct):
    mEditText: Annotated[cTkNGuiTextEditState, 0x0]

    @function_hook("40 55 53 57 48 8D AC 24 ? ? ? ? B8 ? ? ? ? E8 ? ? ? ? 48 2B E0 80 3A")
    def ParseTextForCommands(
        self,
        this: "c_arg_p[cGcTextChatInput]",
        lMessageText: c_arg_p[basic.cTkFixedString[0x3FF]],
    ): ...

    @function_hook("40 55 53 56 57 41 55 48 8D AC 24 ? ? ? ? 48 81 EC ? ? ? ? 48 8B 05 ? ? ? ? 48 8B F9")
    def Update(self, this: "c_arg_p[cGcTextChatInput]", lfTimestep: Annotated[float, c_float]): ...


class cGcTextChatManager(Structure):
    @function_hook("48 89 5C 24 ? 57 48 83 EC ? 48 8D 91 ? ? ? ? 33 FF")
    def Construct(self, this: "c_arg_p[cGcTextChatManager]"): ...

    @function_hook("40 53 48 81 EC ? ? ? ? F3 0F 10 05")
    def Say(
        self,
        this: "c_arg_p[cGcTextChatManager]",
        lsMessageBody: c_arg_p[basic.cTkFixedString[0x3FF]],
        lbSystemMessage: Annotated[bool, c_bool],
    ): ...


class cGcNotificationSequenceStartEvent(Structure):
    @function_hook("48 89 5C 24 ? 57 48 83 EC ? 48 8B 81 ? ? ? ? 48 8D 91 ? ? ? ? 44 8B 81")
    def DeepInterstellarSearch(self, this: "c_arg_p[cGcNotificationSequenceStartEvent]") -> c_char: ...


class cGcScanEventSolarSystemLookup(Structure): ...


class cGcScanEventManager(Structure):
    @static_function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 41 56 48 83 EC ? 8B B1")
    @staticmethod
    def PassesPlanetInfoChecks(
        lPlanet: c_arg_p[PlanetGenerationQuery],
        lSolarSystemLookup: c_arg_p[cGcScanEventSolarSystemLookup],
        lbAbandonedSystemInteraction: Annotated[bool, c_bool],
        leBuildingClass: c_uint32,  # eBuildingClass
        lbIsAbandonedOrEmptySystem: Annotated[bool, c_bool],
    ) -> Annotated[bool, c_bool]: ...


class cGcSolarSystemQuery(Structure):
    @function_hook("44 88 4C 24 ? 53 56 57")
    def Run(
        self,
        this: "c_arg_p[cGcSolarSystemQuery]",
        lUA: c_uint64,
        leType: c_int32,  # cGcSolarSystemQuery::Type
        lbGenerateObjectLists: c_bool,  # in 4.13 but not current but probably because not used...
    ): ...


class cGcDiscoveryPageData(Structure): ...


class cGcFrontendTextInput(Structure):
    @function_hook("48 89 5C 24 ? 48 89 74 24 ? 57 48 81 EC ? ? ? ? 8B 81 ? ? ? ? 33 DB")
    def GetResult(
        self,
        this: "c_arg_p[cGcFrontendTextInput]",
        lsToSet: Annotated[str, c_char_p],
    ) -> Annotated[int, c_uint64]: ...


class cGcFrontendModelRenderer(Structure): ...


class cGcFrontendPageDiscovery(Structure):
    @function_hook(
        "4C 89 4C 24 ? 4C 89 44 24 ? 48 89 54 24 ? 48 89 4C 24 ? 55 53 56 57 41 54 41 55 41 56 41 57 48 8D "
        "AC 24 ? ? ? ? B8 ? ? ? ? E8 ? ? ? ? 48 2B E0 48 8B 99"
    )
    def DoDiscoveryView(
        self,
        this: "c_arg_p[cGcFrontendPageDiscovery]",
        lPageData: c_arg_p[cGcDiscoveryPageData],
        lFrontEndTextInput: c_arg_p[cGcFrontendTextInput],
        lFronteEndModelRenderer: c_arg_p[cGcFrontendModelRenderer],
    ): ...

    @static_function_hook(
        "48 89 5C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 55 41 56 41 57 48 8D 6C 24 ? 48 81 EC ? ? ? ? 48 8D 05 ? "
        "? ? ? 41 8B F9"
    )
    @staticmethod
    def GetDiscoveryHintString(
        result: c_arg_p[basic.cTkFixedString[0x40]],
        leTileType: c_uint32,  # eTileType
        leCreatureType: Annotated[enums.cGcCreatureTypes, c_enum32[enums.cGcCreatureTypes]],
        leRarity: Annotated[enums.cGcRarity, c_enum32[enums.cGcRarity]],
        leActiveTime: Annotated[enums.cGcCreatureActiveTime, c_enum32[enums.cGcCreatureActiveTime]],
        leHemisphere: Annotated[enums.cGcCreatureHemiSphere, c_enum32[enums.cGcCreatureHemiSphere]],
    ): ...


class cTkLanguageManagerBase(PartialStruct):
    meRegion: Annotated[c_enum32[enums.eLanguageRegion], Field(c_enum32[enums.eLanguageRegion], 0x8)]

    @function_hook("48 89 6C 24 ? 48 89 74 24 ? 57 48 83 EC ? 0F 57 C0 49 8B E8")
    def Translate_internal(
        self,
        this: "c_arg_p[cTkLanguageManagerBase]",
        lpacText: Annotated[str, c_char_p],
        lpacDefaultReturnValue: c_arg_p[basic.TkID0x20],
    ) -> Annotated[str, c_char_p]:
        """The actual game Translate function"""
        ...

    @function_hook("48 89 5C 24 ? 48 89 74 24 ? 57 48 81 EC ? ? ? ? 33 DB C6 44 24")
    def Load(
        self,
        this: "c_arg_p[cTkLanguageManagerBase]",
        a2: Annotated[str, c_char_p],
        a3: Annotated[bool, c_bool],
    ): ...


class cTkLanguageManager(cTkLanguageManagerBase):
    @static_function_hook(
        "48 83 EC ? 65 48 8B 04 25 ? ? ? ? B9 ? ? ? ? 48 8B 00 8B 04 01 39 05 ? ? ? ? 0F 8F ? ? ? ? 48 8D 05 "
        "? ? ? ? 48 83 C4 ? C3 4C 89 00"
    )
    @staticmethod
    def GetInstance() -> Annotated[int, c_uint64]: ...

    @staticmethod
    def Translate(value: str) -> str:
        """Translate the provided string into whatever language is currently chosen for the game."""
        if language_manager := cTkLanguageManager.GetInstance():
            instance = map_struct(language_manager, cTkLanguageManagerBase)
            res = instance.Translate_internal(value, None)  # type: ignore
            if res:
                return str(res)
        return ""


class cGcCreatureComponent(PartialStruct):
    mMarkerPoint: Annotated[cGcMarkerPoint, 0x170]

    @function_hook("48 8B C4 55 56 41 56 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 48 8B 51")
    def Prepare(self, this: "c_arg_p[cGcCreatureComponent]"): ...


class cEgSceneGraphResource(Structure):
    @function_hook("4C 89 44 24 ? 55 53 56 57 41 55 41 56 48 8D AC 24")
    def ParseData(
        self,
        this: "c_arg_p[cEgSceneGraphResource]",
        lData: c_uint64,  # std::string *
        lpParent: c_uint64,  # cEgSceneNodeTemplate *
    ) -> c_char:
        """Note: This function pattern is incorrect. Do not use it."""
        ...


class cGcApplicationBootState(Structure):
    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 56 57 41 54 41 56 41 57 48 81 EC ? ? ? ? 45 33 FF")
    def Update(
        self,
        this: "c_arg_p[cGcApplicationBootState]",
        lfTimeStep: Annotated[float, c_float],
    ) -> Annotated[int, c_uint64]: ...


class cGcPlayerDiscoveryHelper(Structure):
    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 48 89 4C 24 ? 57 48 81 EC ? ? ? ? 48 8B 1D")
    def GetDiscoveryWorth(
        self,
        this: "c_arg_p[cGcPlayerDiscoveryHelper]",
        lDiscoveryData: c_arg_p[cGcDiscoveryData],
    ) -> Annotated[int, c_uint64]: ...


class MenuAction(PartialStruct):
    # This looks like it might not have changes since 4.13
    _total_size_ = 0xE0
    mActionIcon: Annotated[int, Field(c_int32, 0x0)]
    meAction: Annotated[c_enum32[enums.cGcQuickMenuActions], 0x4]
    mbUseInventryElement: Annotated[bool, Field(c_bool, 0x8)]
    mInventoryElement: Annotated[nmse.cGcInventoryElement, 0x10]
    mActionInventory: Annotated[c_uint8 * 4, 0x40]
    mActionInventoryIndex: Annotated[nmse.cGcInventoryIndex, 0x44]
    mbDisabled: Annotated[bool, Field(c_bool, 0x4C)]
    mbShowBackground: Annotated[bool, Field(c_bool, 0x4D)]
    meWeaponMode: Annotated[c_enum32[enums.cGcPlayerWeapons], 0x50]
    mbGlow: Annotated[bool, Field(c_bool, 0x54)]
    mbAllowPrimaryWhenDisabled: Annotated[bool, Field(c_bool, 0x55)]
    mbDisableWhenNotSelected: Annotated[bool, Field(c_bool, 0x56)]
    mPrimaryColour: Annotated[basic.Colour, 0x60]
    mSecondaryColour: Annotated[basic.Colour, 0x70]
    mbAnimateIn: Annotated[bool, Field(c_bool, 0x80)]
    miSavedActionIndex: Annotated[int, Field(c_int32, 0x84)]
    mActionID: Annotated[basic.TkID0x10, 0x88]
    mName: Annotated[basic.cTkFixedString0x40, 0x98]
    miBoundHotAction: Annotated[int, Field(c_int32, 0xD8)]

    @function_hook(
        "48 89 5C 24 ? 48 89 74 24 ? 57 48 83 EC ? 89 11 48 8B F1 44 89 41 ? 0F 57 C0 C6 41 ? ? 33 FF 48 83 "
        "C1 ? 41 0F B6 D9 0F 11 01 48 C7 41 ? ? ? ? ? 89 79 ? E8 ? ? ? ? 0F 28 05 ? ? ? ? 48 8D 15 ? ? ? ? "
        "0F B6 44 24"
    )
    def MenuAction(
        self,
        this: "c_arg_p[MenuAction]",
        lActionIcon: Annotated[int, c_int32],
        leAction: Annotated[enums.cGcQuickMenuActions, c_enum32[enums.cGcQuickMenuActions]],
        lbDisabled: Annotated[bool, c_bool],
        lbShowBackground: Annotated[bool, c_bool],
    ): ...


class QuickMenuRenderState(PartialStruct):
    msControlsString: Annotated[basic.cTkFixedString0x100, 0x0]
    msExtraControlsString: Annotated[basic.cTkFixedString0x100, 0x100]
    mbShowMenu: Annotated[bool, Field(c_bool, 0x200)]
    mbShowCategories: Annotated[bool, Field(c_bool, 0x201)]
    maCategories: Annotated[
        tuple[basic.TkID0x20, basic.TkID0x20, basic.TkID0x20],
        Field(basic.TkID0x20 * 3, 0x208),
    ]
    mfCursorX: Annotated[float, Field(c_float, 0x268)]
    mfCursorY: Annotated[float, Field(c_float, 0x268)]
    mLabelID: Annotated[basic.cTkFixedString0x200, 0x270]
    mLabelTextColour: Annotated[basic.Colour, 0x470]
    mLabelBGColour: Annotated[basic.Colour, 0x480]
    mItemName: Annotated[basic.cTkFixedString0x80, 0x490]
    mbShowChargeArrows: Annotated[bool, Field(c_bool, 0x510)]
    mbForceShowUpArrow: Annotated[bool, Field(c_bool, 0x511)]
    mbShowBackButton: Annotated[bool, Field(c_bool, 0x512)]
    mNextActions: Annotated[basic.TkStd.tk_vector[MenuAction], 0x518]
    mPreviousAction: Annotated[MenuAction, 0x528]
    mCurrentActions: Annotated[basic.TkStd.tk_vector[MenuAction], 0x608]
    mbItemChanged: Annotated[bool, Field(c_bool, 0x618)]
    miCurrentAction: Annotated[int, Field(c_int32, 0x6B4)]
    miNextAction: Annotated[int, Field(c_int32, 0x6B8)]
    mbWrapCurrentActions: Annotated[bool, Field(c_bool, 0x6BC)]
    miCurrentActionDepth: Annotated[int, Field(c_int32, 0x6C0)]
    mbCurrentActionIsSubMenu: Annotated[bool, Field(c_bool, 0x6C8)]


class cGcQuickActionMenu(PartialStruct):
    class ActionTable(PartialStruct):
        miCurrentActionDepth: Annotated[int, Field(c_int32, 0x0)]
        maActionDepths: Annotated[
            tuple[
                basic.TkStd.tk_vector[MenuAction],
                basic.TkStd.tk_vector[MenuAction],
                basic.TkStd.tk_vector[MenuAction],
            ],
            Field(basic.TkStd.tk_vector[MenuAction] * 3, 0x8),
        ]
        maSelectedActions: Annotated[tuple[int, int, int], Field(c_int32 * 3, 0x38)]

    mActionTable: Annotated[ActionTable, 0xA050]
    mbEnteredSubMenu: Annotated[bool, Field(c_bool, 0xA16C)]

    @function_hook("44 88 44 24 ? 48 89 4C 24 ? 55 53 56 57 41 54 41 57")
    def TriggerAction(
        self,
        this: "c_arg_p[cGcQuickActionMenu]",
        lAction: c_arg_p[MenuAction],
        lbCalledAsMenu: Annotated[bool, c_bool],
    ) -> Annotated[bool, c_bool]: ...

    @function_hook("48 63 81 ? ? ? ? F3 0F 10 05 ? ? ? ? F3 0F 11 81")
    def TriggerCurrentAction(self, this: "c_arg_p[cGcQuickActionMenu]") -> Annotated[bool, c_bool]:
        """Trigger the current action. If this returns True, then the quick menu will close."""
        ...

    @function_hook(
        "48 89 54 24 ? 48 89 4C 24 ? 55 53 56 57 41 54 41 55 41 56 41 57 48 8D AC 24 ? ? ? ? B8 ? ? ? ? E8 ? "
        "? ? ? 48 2B E0 48 8B F1"
    )
    def UpdateActions(
        self,
        this: "c_arg_p[cGcQuickActionMenu]",
        lOutUpdatedRenderState: c_arg_p[QuickMenuRenderState],
    ): ...

    @function_hook("48 89 4C 24 ? 55 56 57 41 55 48 8D AC 24 ? ? ? ? 48 81 EC")
    def UpdateActionString(
        self, this: "c_arg_p[cGcQuickActionMenu]", lsActionString: c_arg_p[basic.cTkFixedString0x80]
    ): ...

    @function_hook("4C 89 44 24 ? 48 89 4C 24 ? 55 57 41 54 41 55")
    def Update(
        self,
        this: "c_arg_p[cGcQuickActionMenu]",
        lfTimeStep: Annotated[float, c_float],
        lOutUpdatedRenderState: c_arg_p[QuickMenuRenderState],
    ): ...

    @function_hook("40 53 48 83 EC ? 48 8B 05 ? ? ? ? 4C 8B D2 48 8B D9 44 8B 88")
    def UpdateInWorldUISelection(
        self,
        this: "c_arg_p[cGcQuickActionMenu]",
        lOutUpdatedRenderState: c_arg_p[QuickMenuRenderState],
    ): ...

    @function_hook("48 89 5C 24 ? 48 89 74 24 ? 57 48 83 EC ? 66 0F 6F 05 ? ? ? ? 48 8B D9 48 8B 0D")
    def Close(
        self, this: "c_arg_p[cGcQuickActionMenu]", lbForceClose: Annotated[bool, c_bool]
    ) -> Annotated[bool, c_bool]: ...


class cGcPurchaseableItem(PartialStruct):
    # Found in cGcPurchaseableItem::Update
    mePurchaseState: Annotated[int, Field(c_int32, 0x0)]  # cGcPurchaseableItem::ePurchaseState
    mItemType: Annotated[int, Field(c_int32, 0x4)]  # cGcPurchaseableItem::ePurchaseableItem
    mItemResource: Annotated[cTkSmartResHandle, 0x8]
    mItemNode: Annotated[basic.TkHandle, 0xC]
    mbIsFree: Annotated[bool, Field(c_bool, 0x20)]
    mbIsGift: Annotated[bool, Field(c_bool, 0x21)]
    mbIsReward: Annotated[bool, Field(c_bool, 0x22)]
    mbAddAdditionalItem: Annotated[bool, Field(c_bool, 0x31)]
    mbCleanResource: Annotated[bool, Field(c_bool, 0x1061)]
    mLinkedEntitlementId: Annotated[basic.TkID0x10, 0x1068]
    mLinkedEntitlementRewardId: Annotated[basic.TkID0x10, 0x1078]

    @function_hook("F3 0F 11 4C 24 ? 55 53 56 57 41 54 41 56 41 57 48 8D AC 24 ? ? ? ? B8")
    def Update(
        self,
        this: "c_arg_p[cGcPurchaseableItem]",
        lfTimeStep: Annotated[float, c_float],
        a3: c_int64,
        a4: c_uint64,
    ): ...


class cGcApplicationGameModeSelectorState(PartialStruct):
    mPhase: Annotated[int, Field(c_uint32, 0xA60)]  # ModeSelectorPhase::Enum

    @function_hook(
        "48 8B C4 55 53 56 57 41 54 41 56 41 57 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 0F 29 70 ? 48 8B F9"
    )
    def Update(
        self,
        this: "c_arg_p[cGcApplicationGameModeSelectorState]",
        lfTimeStep: Annotated[float, c_float],
        # NOTE: This may have more arguments... 4 total in 4.13 exe, quite a few in mac binary.
    ): ...


@static_function_hook(
    "48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 41 54 41 55 41 56 41 57 48 83 EC ? 33 FF 48 8D 59"
)
def GenerateModdedFilepath(
    Src: Annotated[str, c_char_p],
    Result: Annotated[str, c_char_p],
    lpacResultDirectory: Annotated[str, c_char_p],
    lpacBaseFilename: Annotated[str, c_char_p],
    lpacDirectory: Annotated[str, c_char_p],
    lbIsGlobal: Annotated[bool, c_bool],
) -> Annotated[int, c_uint64]:  # Length of generated filename.
    """Generate the filepath for the modded file to be written.

    Parameters
    ----------
    Result
        The full path to the file to be written.
    lpacResultDirectory
        The full directory path the file will be written in.
    lpacBaseFilename
        The filename to be written.
    lpacDirectory
        The directory the file is to be written to relative to the archive root.
    lbIsGlobal
        Indicates whether the file is a global. This is different to a "globals" file. This refers to files
        which are outside of mods (generally the TkGraphicsSettings.mxml and TkGameSettings.mxml).
    """
    ...


class cTkFileSystem(PartialStruct):
    class Data(PartialStruct):
        mbMountBanks: Annotated[bool, Field(c_bool, 0x4658)]
        mbBanksTransparent: Annotated[bool, Field(c_bool, 0x4659)]
        mbIsModded: Annotated[bool, Field(c_bool, 0x465A)]
        mbIsTampered: Annotated[bool, Field(c_bool, 0x465B)]
        mArchiveRoot: Annotated[basic.cTkFixedString0x100, 0x465C]
        mModArchiveRoot: Annotated[basic.cTkFixedString0x100, 0x475C]
        mWorkingRoot: Annotated[basic.cTkFixedString0x100, 0x485C]
        mArchiveMountPoint: Annotated[basic.cTkFixedString0x100, 0x495C]

        @function_hook(
            "48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 41 54 41 55 41 56 41 57 48 81 EC ? ? ? ? 4C 8D 2D"
        )
        def Data(
            self,
            this: c_arg_p["cTkFileSystem.Data"],
            lbMountBanks: Annotated[bool, c_bool],
            lbBanksTransparent: Annotated[bool, c_bool],
        ) -> Annotated[int, c_uint64]:  # c_arg_p[cTkFileSystem.Data]
            ...

        @function_hook("4C 8B DC 45 88 43 ? 41 57")
        def MountAllArchives(
            self,
            this: c_arg_p["cTkFileSystem.Data"],
            result: c_uint64,  # This is a vector of cTkBankInfo's
            lbCheckTampered: c_bool,
        ): ...

    mpData: Annotated[_Pointer[Data], 0x0]

    @property
    def IsModded(self) -> bool:
        return bool(self.mpData.contents.mbIsModded)

    @static_function_hook(
        "48 83 EC ? 65 48 8B 04 25 ? ? ? ? B9 ? ? ? ? 48 8B 00 8B 04 01 39 05 ? ? ? ? 7F ? 48 8D 05 ? ? ? ? "
        "48 83 C4 ? C3 48 8D 0D ? ? ? ? E8 ? ? ? ? 83 3D ? ? ? ? ? 75 ? 48 8D 0D ? ? ? ? 48 C7 05"
    )
    @staticmethod
    def GetInstance() -> Annotated[int, c_uint64]: ...

    @function_hook("40 55 53 56 57 41 55 48 8D AC 24 ? ? ? ? 48 81 EC ? ? ? ? 48 8D 45")
    def EnumerateDirectory(
        self,
        this: "c_arg_p[cTkFileSystem]",
        lpacPath: Annotated[str, c_char_p],
        lpaacDirectoryNamesOut: c_arg_p[c_char_p],
        liNumEntries: c_int32,
        liMaxStringSize: c_int32,
    ) -> Annotated[int, c_uint64]: ...

    @function_hook("48 8B C4 53 48 81 EC ? ? ? ? 80 3A")
    def NormalisePath(
        self,
        this: "c_arg_p[cTkFileSystem]",
        lpacFileName: Annotated[str, c_char_p],
        lResult: Annotated[str, c_char_p],
        lbSearchWorkingRoot: Annotated[bool, c_bool],
    ) -> Annotated[int, c_uint64]:
        """Take the provided file path and normalise it

        Parameters
        ----------
        lpacFilename
            The file path to normalise.
        lResult
            The resulting normalised path.
        lbSearchWorkingRoot
            If True, then the path will be constructed based off the cTkFileSystem->Data.mWorkingRoot path.
            Otherwise it will use the cTkFileSystem->Data.mArchiveMountPoint path.
        """
        ...

    @function_hook(
        "48 89 5C 24 ? 4C 89 44 24 ? 55 56 57 41 54 41 55 41 56 41 57 48 8D 6C 24 ? 48 81 EC ? ? ? ? 48 8B CA"
    )
    def LoadModDirectory(
        self,
        this: "c_arg_p[cTkFileSystem]",
        lpacPath: Annotated[str, c_char_p],
        # In memory, the following is a preallocated array of 4096 ptrs.
        lpaacDirectoryNamesOut: c_arg_p[c_char_p],
        liMaxDirectories: Annotated[int, c_int32],
        liMaxStringSize: Annotated[int, c_int32],
        a6: c_uint64,
    ) -> Annotated[int, c_uint64]:
        """Return the number of contained files in a directory. This will be called on the MODS/ directory
        and any child directories."""
        ...

    @function_hook(
        "48 89 5C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 4C 89 74 24 ? 55 48 8D AC 24 ? ? ? ? 48 81 EC ? ? ? ? 48 "
        "8B FA 48 8B F1"
    )
    def MountSearchPath(
        self,
        this: "c_arg_p[cTkFileSystem]",
        lpacPathName: Annotated[str, c_char_p],
        lpacMountPoint: Annotated[str, c_char_p],
        luLoadOrder: Annotated[int, c_uint8],
        lbMountFromBanks: Annotated[bool, c_bool],
        liOverlayID: c_arg_p[c_int32],
        lbModify: Annotated[bool, c_bool],
    ) -> Annotated[bool, c_bool]: ...

    @function_hook("48 81 EC ? ? ? ? 41 B1")
    def CreatePath(self, this: "c_arg_p[cTkFileSystem]", lpacPath: Annotated[str, c_char_p]): ...

    @function_hook(
        "48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 41 56 48 83 EC ? 48 8B 5C 24 ? 49 8B E9"
    )
    def Write(
        self,
        this: "c_arg_p[cTkFileSystem]",
        lpData: c_void_p,
        liSize: c_uint64,
        liNumElements: c_uint64,
        lFile: c_uint64,  # FIOS2HANDLE *
    ) -> Annotated[int, c_uint64]: ...

    @function_hook("48 89 5C 24 ? 57 48 81 EC ? ? ? ? 45 85 C0")
    def Open(
        self,
        this: "c_arg_p[cTkFileSystem]",
        lpacFileName: Annotated[str, c_char_p],
        leMode: Annotated[enums.eFileOpenMode, c_enum32[enums.eFileOpenMode]],
    ) -> Annotated[int, c_uint64]:  # FIOS2HANDLE *
        ...

    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 48 83 EC ? 48 8B 5C 24 ? 49 8B F1")
    def Read(
        self,
        this: "c_arg_p[cTkFileSystem]",
        lpData: c_void_p,
        liSize: Annotated[int, c_int64],
        liNumElements: Annotated[int, c_int64],
        lFile: c_arg_p[basic.FIOS2HANDLE],
    ) -> Annotated[int, c_int64]: ...

    @function_hook("40 53 48 81 EC ? ? ? ? 45 33 C9 C6 44 24")
    def GetFileSize(
        self,
        this: "c_arg_p[cTkFileSystem]",
        lpacPath: Annotated[str, c_char_p],
    ) -> Annotated[int, c_int64]: ...

    @function_hook(
        "48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 41 56 48 81 EC ? ? ? ? 4C 8B B4 24 ? ? ? ? "
        "49 8B F9"
    )
    def ReadFromPath(
        self,
        this: "c_arg_p[cTkFileSystem]",
        lpData: c_void_p,
        liOffset: Annotated[int, c_int64],
        liSize: Annotated[int, c_int64],
        liNumElements: Annotated[int, c_int64],
        lpacPath: Annotated[str, c_char_p],
        lbUseCache: Annotated[bool, c_bool],
    ) -> Annotated[int, c_uint64]:
        """Read the file from disk.

        Parameters
        ----------
        lpData
            A pointer to the data which is read from the file. This should be allocated and then deallocated
            by the cTkMemoryManager.
        liOffset
            The offset to read data from in the file. Pretty much always 0.
        liSize
            The total amount of bytes to read. Should always be the size of the file.
        liNumElements
            The number of elements to read. Pretty much always 1.
        lpacPath
            The path relative to the workingRoot (usually the GAMEDATA folder)
        lbUseCache
            Whether to use the file system cache.
        """
        ...


# Note: There is no corresponding class in the 4.13 binary, nor in the mac binary unfortunately.
# All method names are guessed.
class cGcModManager(PartialStruct):
    _total_size_ = 0x140  # Roughly, based on the cGcModManager::GetInstance

    class ModInfo(PartialStruct):
        # This struct and its info is mostly determined from memory. Also the 4.13 debug build.
        _total_size_ = 0x640
        mSavedData: Annotated[nmse.cGcModSettingsInfo, 0x0]
        mThumbailPath: Annotated[basic.cTkFixedString0x400, 0x130]
        mMountPath: Annotated[basic.cTkFixedString0x100, 0x530]
        miOverlayID: Annotated[int, Field(c_int32, 0x630)]  # or cGcModManager::eModState meState
        mbActive: Annotated[bool, Field(c_bool, 0x634)]
        mbHasGlobals: Annotated[bool, Field(c_bool, 0x635)]
        mbHasBaseParts: Annotated[bool, Field(c_bool, 0x636)]
        mbHasLoc: Annotated[bool, Field(c_bool, 0x637)]
        mbNeedsMounting: Annotated[bool, Field(c_bool, 0x638)]

    @static_function_hook(
        "48 83 EC ? 65 48 8B 04 25 ? ? ? ? B9 ? ? ? ? 48 8B 00 8B 04 01 39 05 ? ? ? ? 0F 8F ? ? ? ? 48 8D 05 "
        "? ? ? ? 48 83 C4 ? C3 48 8D 0D"
    )
    @staticmethod
    def GetInstance() -> Annotated[int, c_uint64]: ...

    @function_hook("40 55 53 56 57 41 55 41 56 48 8D AC 24 ? ? ? ? B8 ? ? ? ? E8 ? ? ? ? 48 2B E0 33 F6")
    def LoadMods(
        self,
        this: "c_arg_p[cGcModManager]",
        lbIsVR: Annotated[bool, c_bool],
    ) -> Annotated[bool, c_bool]: ...

    @function_hook("48 8B C4 53 55 48 81 EC ? ? ? ? 33 DB")
    def WriteSettings(self, this: "c_arg_p[cGcModManager]", a2: Annotated[bool, c_bool]): ...

    mLoadedMods: Annotated[basic.TkStd.tk_vector[ModInfo], 0x0]
    mSavedSettings: Annotated[nmse.cGcModSettings, 0x60]
    mbIsVR: Annotated[bool, Field(c_bool, 0x78)]
    mbBootingAfterModsCrash: Annotated[bool, Field(c_bool, 0x79)]
    miMountedMods: Annotated[int, Field(c_int32, 0x7C)]
    miUniqueIDCounter: Annotated[int, Field(c_int32, 0x80)]


class cTkMemoryManager(Structure):
    @function_hook("44 89 4C 24 ? 4C 89 44 24 ? 53")
    def Malloc(
        self,
        this: "c_arg_p[cTkMemoryManager]",
        liSize: Annotated[int, c_int32],
        lpacFile: Annotated[int, c_uint64],  # const char *
        liLine: Annotated[int, c_int32],
        lpacFunction: Annotated[int, c_uint64],  # const char *
        liAlign: Annotated[int, c_int32],
        liPool: Annotated[int, c_int32],
    ) -> c_void_p:
        """Hello Games' internal memory allocation function. This is used extensively.
        Hook with extreme caution! Doing so may easily crash the game or cause it to run VERY slow."""
        ...

    @function_hook("48 85 D2 0F 84 ? ? ? ? 53 41 56")
    def Free(
        self,
        this: "c_arg_p[cTkMemoryManager]",
        lpPointer: c_void_p,
        liPool: Annotated[int, c_int32],
    ):
        """Hello Games' internal memory freeing function. Never call this function with an lpPointer value
        that was not generated by a Malloc call previously from NMS.py, and never try and clear memory
        allocated by the game itself otherwise you will almost certainly crash the game."""
        ...

    @contextmanager
    def TemporaryMemory(self, size: int) -> Generator[memoryview | None, None, None]:
        """Create a temporary block of memory of the specified size.
        This will return a memoryview which can then be modified"""
        addr = None
        try:
            if (addr := self.Malloc(size, 0, 0, 0, 16, -1)) is not None:
                yield _get_memview_with_size(int(addr), size)
        finally:
            if addr is not None:
                self.Free(addr, -1)


class cGcOptionsMenuState(PartialStruct):
    meType: Annotated[c_enum32[enums.eOptionsMenu], 0x0]


class cGcFrontendPageOptions_Container(ContainerStruct):
    mOpenMenuIndex: Annotated[
        c_uint32, Pattern("83 3D ? ? ? ? ? 0F 84 ? ? ? ? 48 89 9C 24 ? ? ? ? 48 8D 4C 24")
    ]
    mOpenMenus: Annotated[_Pointer[_Pointer[cGcOptionsMenuState]], Pattern("48 8B 05 ? ? ? ? FF C9 48 8B 9D")]


GcFrontendPageOptions = cGcFrontendPageOptions_Container()


class cGcFrontendPageOptions(Structure):
    @function_hook(
        "48 8B C4 55 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 48 89 58 ? 48 89 70 ? 48 8B F1 48 89 78 ? 48 8B 3D"
    )
    def DoCameraOptions(self, this: "c_arg_p[cGcFrontendPageOptions]"): ...

    @static_function_hook("40 55 48 8D AC 24 ? ? ? ? B8 ? ? ? ? E8 ? ? ? ? 48 2B E0 83 3D")
    @staticmethod
    def DoOptions(): ...

    @function_hook("48 8B C4 55 53 56 57 41 54 41 55 41 56 41 57 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 48 8B 99")
    def DoGameSwitcher(self, this: "c_arg_p[cGcFrontendPage]"): ...

    @static_function_hook("48 89 5C 24 ? 48 89 74 24 ? 57 48 81 EC ? ? ? ? 8B D9")
    @staticmethod
    def RequestOptionsPage(
        leMenu: Annotated[enums.eOptionsMenu, c_enum32[enums.eOptionsMenu]],
        lUnknown: Annotated[bool, c_bool],
    ): ...


class cGcFloatOptions(PartialStruct):
    mStep1: Annotated[float, Field(c_float, 0x0)]
    mStep2: Annotated[float, Field(c_float, 0x4)]
    mpacSuffix: Annotated[c_char_p, 0x8]
    mUnknown: Annotated[int, Field(c_uint64, 0x10)] = 0


class cGcIntOptions(PartialStruct):
    mStep1: Annotated[int, Field(c_int32, 0x0)]
    mStep2: Annotated[int, Field(c_int32, 0x4)]
    mpacSuffix: Annotated[c_char_p, 0x8]
    mUnknown: Annotated[int, Field(c_uint64, 0x10)] = 0


class cGcBooleanOptions(PartialStruct):
    mpacEnabledString: Annotated[c_char_p, 0x0]
    mpacDisabledString: Annotated[c_char_p, 0x8]


class cGcButtonOptions(PartialStruct):
    mbRequireLongPress: Annotated[bool, Field(c_bool, 0x0)]


class cGcOptionsPageUI(Structure):
    class eWidget(IntEnum):
        Header = 0x0
        Button1 = 0x1
        Button2 = 0x2
        Arrows = 0x3
        Quality = 0x4

    @function_hook(
        "48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 41 56 41 57 48 83 EC ? 33 DB 48 8D 79 ? 89 59"
    )
    def BeginList(
        self,
        this: "c_arg_p[cGcOptionsPageUI]",
        lpacMainText: Annotated[str, c_char_p],
        lpacDescriptionText: Annotated[str, c_char_p],
        liCurrentValue: Annotated[int, c_int32],
        liDefaultValue: Annotated[int, c_int32],
        a6: c_arg_p[c_int32],
    ): ...

    @static_function_hook("48 89 5C 24 ? 48 89 74 24 ? 57 48 83 EC ? 0F 57 C0 33 C0")
    @staticmethod
    def BeginPage(lpOptionsPage: c_arg_p[cGcFrontendPageOptions]): ...

    @static_function_hook("48 8B C4 55 57 48 8D 68 ? 48 81 EC ? ? ? ? 83 79")
    @staticmethod
    def EndPage(lpOptionsPage: c_arg_p[cGcFrontendPageOptions]): ...

    @function_hook("4C 8B DC 4D 89 43 ? 49 89 53 ? 49 89 4B ? 53 55 57")
    def QualityOption(
        self,
        this: "c_arg_p[cGcOptionsPageUI]",
        lpacOptionName: Annotated[str, c_char_p],
        lpacDescriptionLocKey: Annotated[str, c_char_p],
        leValue: Annotated[enums.eGraphicsDetail, c_enum32[enums.eGraphicsDetail]],
        leDefaultValue: Annotated[enums.eGraphicsDetail, c_enum32[enums.eGraphicsDetail]],
    ) -> Annotated[int, c_uint64]: ...

    @function_hook("40 53 48 83 EC ? 48 63 41 ? 48 8D 59")
    def ListOption(
        self,
        this: "c_arg_p[cGcOptionsPageUI]",
        lpacOptionText: Annotated[str, c_char_p],
        liValue: Annotated[int, c_int32],
    ): ...

    @static_function_hook("4C 89 44 24 ? 56 57 41 55")
    @staticmethod
    def Boolean(
        lpOptionsPage: c_arg_p[cGcFrontendPageOptions],
        lpacOptionName: Annotated[str, c_char_p],
        lpacDescriptionLocKey: Annotated[str, c_char_p],
        lCurrentValue: Annotated[int, c_uint8],
        lDefaultValue: Annotated[int, c_uint8],
        lpBooleanOptions: c_arg_p[cGcBooleanOptions],
    ) -> Annotated[bool, c_bool]: ...

    @static_function_hook("48 89 5C 24 ? 48 89 6C 24 ? 56 57 41 57 48 81 EC ? ? ? ? 32 DB")
    @staticmethod
    def Button(
        lpOptionsPage: c_arg_p[cGcFrontendPageOptions],
        lpacOptionName: Annotated[str, c_char_p],
        lpacDescriptionLocKey: Annotated[str, c_char_p],
        lpButtonOptions: c_arg_p[cGcButtonOptions],
    ) -> Annotated[bool, c_bool]: ...

    @static_function_hook("F3 0F 11 5C 24 ? 55 53 41 54")
    @staticmethod
    def Float(
        lpOptionsPage: c_arg_p[cGcFrontendPageOptions],
        lpacOptionName: Annotated[str, c_char_p],
        lpacDescriptionLocKey: Annotated[str, c_char_p],
        lCurrentValue: Annotated[float, c_float],
        lDefaultValue: Annotated[float, c_float],
        lMinValue: Annotated[float, c_float],
        lMaxValue: Annotated[float, c_float],
        lpFloatOptions: c_arg_p[cGcFloatOptions],
    ) -> Annotated[float, c_float]: ...

    @static_function_hook("48 89 5C 24 ? 57 48 83 EC ? 83 79 ? ? 48 8B DA")
    @staticmethod
    def Header(
        lpOptionsPage: c_arg_p[cGcFrontendPageOptions],
        lpacHeaderName: Annotated[str, c_char_p],
        lHeaderIndex: Annotated[enums.cGcOptionsUIHeaderIcons, c_enum32[enums.cGcOptionsUIHeaderIcons]],
    ): ...

    @static_function_hook("44 89 4C 24 ? 4C 89 44 24 ? 55 56 41 57")
    @staticmethod
    def Int(
        lpOptionsPage: c_arg_p[cGcFrontendPageOptions],
        lpacOptionName: Annotated[str, c_char_p],
        lpacDescriptionLocKey: Annotated[str, c_char_p],
        lCurrentValue: Annotated[int, c_int32],
        lDefaultValue: Annotated[int, c_int32],
        lMinValue: Annotated[int, c_int32],
        lMaxValue: Annotated[int, c_int32],
        lpIntOptions: c_arg_p[cGcIntOptions],
    ) -> Annotated[int, c_int32]: ...

    @static_function_hook(
        "48 89 5C 24 ? 48 89 6C 24 ? 56 57 41 55 41 56 41 57 48 83 EC ? 48 8B 81 ? ? ? ? 45 33 FF"
    )
    @staticmethod
    def FinalizePage(
        lpOptionsPage: c_arg_p[cGcFrontendPageOptions],
        lUknown1: Annotated[bool, c_bool],
        lUknown2: Annotated[bool, c_bool],
    ) -> Annotated[int, c_uint64]: ...

    @function_hook(
        "48 89 5C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 55 41 54 41 55 41 56 41 57 48 81 EC ? ? ? ? 48 8D AC 24"
    )
    def GetOrAddElement(
        self,
        this: "c_arg_p[cGcOptionsPageUI]",
        lUnknown: c_uint64,
        lpacWidgetText: Annotated[str, c_char_p],
        leWidgetType: Annotated[eWidget, c_enum32[eWidget]],
    ) -> Annotated[int, c_uint64]: ...


class cGcFrontendPagePortalRunes(Structure):
    @static_function_hook("48 8B C4 44 88 48 20 44 88 40 18 48 89 50 10 55 53 56 57 41 54")
    @staticmethod
    def CheckUAIsValid(
        lTargetUA: c_uint64,
        lModifiedUA: "c_arg_p[cGcGalacticVoxelCoordinate]",
        lbDeterministicRandom: Annotated[bool, c_bool],
        a4: Annotated[bool, c_bool],
    ) -> Annotated[bool, c_bool]: ...

    @function_hook("48 89 54 24 ? 48 89 4C 24 ? 55 57 41 55 41 56 48 8D 6C 24")
    def DoInteraction(
        self,
        this: "c_arg_p[cGcFrontendPagePortalRunes]",
        lpPage: c_arg_p[cGcFrontendPage],
    ): ...


class cGcFrontendPageFunctions(Structure):
    @static_function_hook(
        "4C 89 4C 24 ? 4C 89 44 24 ? 48 89 54 24 ? 48 89 4C 24 ? 55 53 56 57 41 55 41 56 41 57 48 8D AC 24"
    )
    @staticmethod
    def DoEmptySlotPopup(
        lpPage: c_arg_p[cGcFrontendPage],
        lpSlot: c_arg_p[cGcNGuiLayer],
        lEmptySlotActions: c_uint64,  # std::vector<enum ePopupAction,TkSTLAllocatorShim<enum ePopupAction,4,-1> >  # noqa
        lIndex: c_arg_p[nmse.cGcInventoryIndex],
        lpCurrentInventory: c_arg_p[cGcInventoryStore],
    ): ...

    @static_function_hook("48 89 74 24 ? 48 89 7C 24 ? 55 48 8B EC 48 83 EC ? 0F B6 0D")
    @staticmethod
    def SetEmptySlotBackground(
        lpPage: c_arg_p[cGcFrontendPage],
        lpSlot: c_arg_p[cGcNGuiLayer],
        leChoice: Annotated[int, c_uint32],
        lbUseSpecialTechSlot: Annotated[bool, c_bool],
    ): ...

    @static_function_hook(
        "48 89 5C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 4C 89 44 24 ? 55 41 54 41 55 41 56 41 57 48 8D 6C 24 ? 48 "
        "81 EC ? ? ? ? 48 8B 85"
    )
    @staticmethod
    def SetPopupBasics(
        lpParentLayer: c_arg_p[cGcFrontendPage],
        lpacTitle: Annotated[str, c_char_p],
        lColour: c_arg_p[basic.Colour],
        lpacDescription: c_arg_p[basic.cTkFixedString0x200],
        lpacSubtitle: c_arg_p[basic.cTkFixedString0x200],
        lpacType: Annotated[str, c_char_p],
        lpacTechTreeCost: Annotated[str, c_char_p],
        lpacTechTreeCostAlt: Annotated[str, c_char_p],
        lbSpecialSubtitle: Annotated[bool, c_bool],
        liAmountToShow: Annotated[int, c_int32],
        lLayerIDOverride: c_uint64,  # __m128i *
    ) -> Annotated[int, c_uint64]:  # cGcNGuiLayer *
        ...

    @static_function_hook("48 85 D2 0F 84 ? ? ? ? 48 8B C4 4C 89 48 ? 4C 89 40")
    @staticmethod
    def DoInventorySlots(
        lpPage: c_arg_p[cGcFrontendPage],
        lpInventoryGuiLayer: c_arg_p[cGcNGuiLayer],
        lpInventory: c_arg_p[cGcInventoryStore],
        lEmptySlotActions: c_uint64,  # std::vector<enum ePopupAction,TkSTLAllocatorShim<enum ePopupAction,4,-1> > *  # noqa
        liInventoryRenderSlotsWide: Annotated[int, c_int32],
        lPopupActions: Annotated[int, c_int32],
        lbDisabled: Annotated[bool, c_bool],
        lMinIndex: c_arg_p[nmse.cGcInventoryIndex],
        liSlotWidth: Annotated[int, c_int32],
        liSlotHeight: Annotated[int, c_int32],
        lbCanHideSlots: Annotated[bool, c_bool],
        liRenderWidth: Annotated[int, c_int32],
        liRenderHeight: Annotated[int, c_int32],
        lbDoCompareScreenSpecialCase: Annotated[bool, c_bool],
        lfScrollOffset: Annotated[float, c_float],
    ): ...

    @static_function_hook("48 8B C4 44 89 48 ? 4C 89 40 ? 48 89 48 ? 55 48 8D A8")
    @staticmethod
    def DoItemPopup(
        lpPage: c_arg_p[cGcFrontendPage],
        lpParentSlot: c_arg_p[cGcNGuiLayer],
        lItem: c_arg_p[nmse.cGcInventoryElement],
        leType: Annotated[int, c_int32],
        lbDisabled: Annotated[bool, c_bool],
        lRecipeId: c_arg_p[basic.TkID0x20],
        lpStore: c_arg_p[cGcInventoryStore],
    ) -> Annotated[int, c_uint64]:  # cGcNGuiLayer *
        ...

    @static_function_hook("48 8B C4 48 89 50 ? 55 53 56 48 8D A8")
    @staticmethod
    def DoToolbar(
        lpPage: c_arg_p[cGcFrontendPage],
        lpParentLayer: c_arg_p[cGcNGuiLayer],
        lpPageGroup: c_uint64,  # cGcFrontendManager::PageGroup *
        lbActive: Annotated[bool, c_bool],
    ): ...


class cTkSystem(Structure):
    @function_hook("80 B9 ? ? ? ? ? 75 ? 83 3D")
    def IntegratedGPUActive(self, this: "c_arg_p[cTkSystem]") -> Annotated[bool, c_bool]: ...

    @static_function_hook(
        "40 53 48 83 EC ? 65 48 8B 04 25 ? ? ? ? B9 ? ? ? ? 48 8B 00 8B 04 01 39 05 ? ? ? ? 7F ? 48 8D 05 ? "
        "? ? ? 48 83 C4 ? 5B C3 48 8D 0D ? ? ? ? E8 ? ? ? ? 83 3D ? ? ? ? ? 75 ? 48 8D 1D ? ? ? ? 48 8B CB "
        "E8 ? ? ? ? 48 8D 0D ? ? ? ? E8 ? ? ? ? 48 8D 0D ? ? ? ? E8 ? ? ? ? 48 8B C3 48 83 C4 ? 5B C3 CC CC "
        "CC CC CC CC CC CC CC CC CC CC 8B 11"
    )
    @staticmethod
    def GetInstance() -> Annotated[int, c_uint64]: ...

    @static_function_hook("48 89 5C 24 ? 48 89 6C 24 ? 57 48 83 EC ? 48 8B E9 8B FA")
    @staticmethod
    def CopyTextToClipboard(lpString: c_char_p, liLength: Annotated[int, c_int64]): ...

    @function_hook("48 89 5C 24 ? 57 48 83 EC ? 48 8B 89 ? ? ? ? 48 8B DA")
    def PasteTextFromClipboard(
        self, this: "c_arg_p[cTkSystem]", lpBuffer: c_char_p, liLength: Annotated[int, c_int64]
    ): ...


class cTkEngineSettings(Structure):
    @function_hook("48 83 EC ? 83 EA ? 74 ? 83 FA")
    def GetSettingSupport(
        self,
        this: "c_arg_p[cTkEngineSettings]",
        leEngineSetting: c_uint32,  # eEngineSetting
    ) -> Annotated[bool, c_bool]: ...


class cTkEngineUtils(Structure):
    @static_function_hook("48 89 5C 24 ? 48 89 74 24 ? 57 48 83 EC ? 41 8B F0 48 8B F9")
    @staticmethod
    def GetMasterModelNode(
        result: c_arg_p[basic.TkHandle],
        lNode: basic.TkHandle,
        lDistance: c_int32,
    ) -> Annotated[int, c_uint64]:  # TkHandle *
        ...

    @static_function_hook("48 83 EC ? 49 8B C0 48 85 D2")
    @staticmethod
    def GetMatricesFromNode(
        lHandle: basic.TkHandle,
        lAbsoluteMatrix: c_arg_p[basic.cTkMatrix34],
        lRelativeMatrix: c_arg_p[basic.cTkMatrix34],
    ) -> c_char: ...

    @static_function_hook("40 53 48 81 EC ? ? ? ? 66 0F 6F 05 ? ? ? ? 8B D9")
    @staticmethod
    def RepositionGroupNode(lGroupNode: basic.TkHandle, lDesiredPosition: c_arg_p[basic.cTkVector3]): ...


class cTkMetaDataXML(Structure):
    @static_function_hook("4C 89 4C 24 ? 4C 89 44 24 ? 48 89 54 24 ? 48 89 4C 24 ? 53 48 83 EC")
    @staticmethod
    def Register(
        lpacName: Annotated[str, c_char_p],
        lWriteFunction: c_uint64,
        lReadFunction: c_uint64,
        lSaveFunction: c_uint64,
    ): ...

    @static_function_hook(
        "48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 41 56 48 83 EC ? 48 8B 05 ? ? ? ? 48 8B E9"
    )
    @staticmethod
    def GetLookup(lpacName: Annotated[str, c_char_p]) -> Annotated[int, c_uint64]: ...


class cGcNGuiNodeInfo(PartialStruct):
    # Found in cGcNGuiNodeInfo::Get. It's the same as 4.13 other than the maChildren type...
    mNode: Annotated[basic.TkHandle, 0x8]
    mString: Annotated[basic.cTkFixedString0x100, 0xC]
    mTypeName: Annotated[basic.cTkFixedString0x80, 0x10C]
    maChildren: Annotated["basic.TkStd.tk_vector[_Pointer[cGcNGuiNodeInfo]]", 0x190]

    @function_hook("48 8B C4 53 55 56 57 41 55 48 81 EC ? ? ? ? 4C 89 60")
    def Get(self, this: "c_arg_p[cGcNGuiNodeInfo]", lNode: basic.TkHandle): ...


class cEgNodeAttachment(Structure):
    pass


class cEgSceneNode(PartialStruct):
    _total_size_ = 0x38
    mLookupHandle: Annotated[basic.TkHandle, 0x8]
    muNameHash: Annotated[int, Field(c_uint32, 0xC)]
    mResHandle: Annotated[cTkSmartResHandle, 0x10]
    muNetworkId: Annotated[int, Field(c_uint32, 0x14)]
    msName: Annotated[cTkSharedPtr[c_char_p], 0x18]  # TODO: This should maybe be a basic.TkStd.tk_string?
    mpAltId: Annotated[cTkSharedPtr[cTkResourceDescriptor], 0x20]
    mpNodeAttachment: Annotated[_Pointer[cEgNodeAttachment], 0x30]


class cEgShaderResource(cEgResource):
    pass


# The following 2 structs are essentially the same as the exported versions, however there seems to be a hash
# at the start. Theoretically the uniform data itself is probably inlined, but we'll map it as a field so that
# if the structure of the exported versions changes then this will too automatically.


class cTkMaterialUniform_Float(PartialStruct):
    mu64Hash: Annotated[int, Field(c_uint64, 0x0)]
    mMaterialUniform: Annotated[nmse.cTkMaterialUniform_Float, 0x10]


class cTkMaterialUniform_UInt(PartialStruct):
    mu64Hash: Annotated[int, Field(c_uint64, 0x0)]
    mMaterialUniform: Annotated[nmse.cTkMaterialUniform_UInt, 0x8]


class cEgMaterialSampler(PartialStruct):
    _total_size_ = 0x68
    msName: Annotated[basic.TkStd.tk_string, 0x0]
    mpTextureResource: Annotated[cTkTypedSmartResHandle[cEgTextureResource], 0x40]


class cEgMaterialResource(cEgResource):
    _total_size_ = 0x2C8
    # Found in cEgMaterialResource::ParseNode
    mShaderFlags: Annotated[int, Field(c_int16, 0x1CC)]
    mMaterialClass: Annotated[int, Field(c_uint8, 0x1CF)]  # Technically enums.cTkMaterialClass
    mpShaderResource: Annotated[cTkTypedSmartResHandle[cEgShaderResource], 0x1D8]
    # NOTE: The following types are actually ankerl::unordered_dense::table
    # The data is stored in a std::vector but it looks like there is extra data afterwards for this type.
    # DO NOT modify this vector as it will certainly break this data type.
    maUniforms_float: Annotated[std.vector[cTkMaterialUniform_Float], 0x1F8]
    maUniforms_uint: Annotated[std.vector[cTkMaterialUniform_UInt], 0x230]
    mSamplers: Annotated[std.vector[cEgMaterialSampler], 0x268]

    @function_hook("48 89 54 24 ? 48 89 4C 24 ? 55 53 57 41 54 41 55 41 56 48 8D AC 24")
    def ParseNode(
        self, this: "c_arg_p[cEgMaterialResource]", lData: nmse.cTkMaterialData
    ) -> Annotated[bool, c_bool]: ...


class cEgJointNode(cEgSceneNode):
    _total_size = 0xA0

    _mpParentModel: Annotated[int, Field(c_uint64, 0x48)]
    mBaseMatrix: Annotated[basic.cTkMatrix34, 0x50]
    muJointIndex: Annotated[int, Field(c_uint32, 0x90)]

    @property
    def mParentModel(self) -> "cEgModelNode":
        return cEgModelNode.from_address(self._mpParentModel)


class cEgBoundingBox(PartialStruct):
    mMin: Annotated[basic.Vector3f, 0x0]
    mMax: Annotated[basic.Vector3f, 0x0]


class cEgAnimationController(PartialStruct):
    # Passed into cEgAnimationController::EvalCommandListInternal in cEgModelNode::Animate
    mAdditivePose: Annotated[basic.TkStd.tk_vector[AnimTransform], 0xB0]
    maNodeToJoint: Annotated[basic.TkStd.tk_vector[c_int32], 0xC0]
    maJointToNode: Annotated[basic.TkStd.tk_vector[c_int32], 0xD0]
    mabIgnoreAnimation: Annotated[basic.TkStd.tk_vector[c_bool], 0xE0]
    mbDirty: Annotated[bool, Field(c_bool, 0x184)]


# class cEgRenderableSceneNode(cEgSceneNode):
#     # These are found in cEgRenderableSceneNode::cEgRenderableSceneNode.
#     mpMaterialResource: Annotated[cTkTypedSmartResHandle[cEgMaterialResource], 0x38]
#     _mpParentModel: Annotated[int, Field(c_uint64, 0x48)]

#     @property
#     def mpParentModel(self) -> "c_arg_p[cEgModelNode]":
#         return map_struct(get_addressof(self._mpParentModel), c_arg_p[cEgModelNode])


class cEgModelNode(cEgSceneNode):
    class AnimationWorkBuffer(PartialStruct):
        maPose: Annotated[_Pointer[basic.cTkMatrix34], 0x0]
        maRelativeModelMatrix: Annotated[_Pointer[basic.cTkMatrix34], 0x8]
        mLocalAabb: Annotated[cEgBoundingBox, 0x10]

    class cEgSkinningData(PartialStruct):
        _total_size_ = 0x20
        mSkinMatrixInds: Annotated[basic.TkStd.tk_vector[c_uint16], 0x0]
        mSkinMatrixRows: Annotated[basic.TkStd.tk_vector[basic.Vector4f], 0x10]

    mpGeometryResource: Annotated[cTkTypedSmartResHandle[cEgGeometryResource], 0x38]
    mpSkinMatricesHash: Annotated[int, Field(c_uint64, 0x58)]
    muVertBufferIndex: Annotated[int, Field(c_uint32, 0x68)]
    # mRenderableList: Annotated[basic.TkStd.tk_vector[_Pointer[cEgRenderableSceneNode]], 0x70]
    # Found at the top of cEgModelNode::UpdateGeometry and cEgModelNode::PrepAnimate
    mAnimationController: Annotated[cEgAnimationController, 0xA0]
    mSkinMatrices: Annotated[basic.std_unordered_map[cEgSkinningData], 0x250]
    mJointList: Annotated[basic.TkStd.tk_vector[_Pointer[cEgJointNode]], 0x280]
    maJointIndex: Annotated[basic.TkStd.tk_vector[c_int32], 0x290]
    mpSkinningData: Annotated[_Pointer[cEgSkinningData], 0x298]
    maJointParentIndex: Annotated[basic.TkStd.tk_vector[c_int32], 0x2A0]
    # Found at the top of cEgModelNode::Animate
    mAnimWorkBuf: Annotated[AnimationWorkBuffer, 0x360]

    @function_hook("40 55 57 48 8D AC 24 ? ? ? ? 48 81 EC ? ? ? ? 48 8B 51 ? 48 8B F9 E8")
    def UpdateGeometry(self, this: "c_arg_p[cEgModelNode]") -> c_char: ...

    @function_hook("40 55 41 57 48 8D AC 24 ? ? ? ? 48 81 EC ? ? ? ? 48 83 B9")
    def Animate(self, this: "c_arg_p[cEgModelNode]"): ...


class cEgMeshNodeTemplate(PartialStruct):
    pass


class cEgMeshNode(cEgSceneNode):
    _total_size_ = 0xE0
    # These top two are found in cEgRenderableSceneNode::cEgRenderableSceneNode.
    # Most of the remaining fields are found in cEgMeshNode::cEgMeshNode.
    mpMaterialResource: Annotated[cTkTypedSmartResHandle[cEgMaterialResource], 0x38]
    mpParentModel: Annotated[_Pointer[cEgModelNode], 0x48]
    miNodeIndex: Annotated[int, Field(c_int32, 0x58)]
    miNodeLOD: Annotated[int, Field(c_int32, 0x5C)]

    mAABBMinBox: Annotated[basic.Vector4f, 0x60]
    mAABBMaxBox: Annotated[basic.Vector4f, 0x70]
    unknownVector: Annotated[basic.Vector4f, 0x80]
    # mUserData: Annotated[basic.Vector4f, 0xA0]  # Where does this go?

    muBatchStart: Annotated[int, Field(c_uint32, 0x98)]
    muBatchCount: Annotated[int, Field(c_uint32, 0x9C)]
    muBatchStartPhysics: Annotated[int, Field(c_uint32, 0xA0)]
    muVertRStart: Annotated[int, Field(c_uint32, 0xA4)]
    muVertREnd: Annotated[int, Field(c_uint32, 0xA8)]
    muVertRStartPhysics: Annotated[int, Field(c_uint32, 0xAC)]
    muVertREndPhysics: Annotated[int, Field(c_uint32, 0xB0)]
    muBvVertStart: Annotated[int, Field(c_uint32, 0xB4)]
    muBvVertEnd: Annotated[int, Field(c_uint32, 0xB8)]
    # Note: This first and last skin mat refer to the index in the cEgModelNode.mSkinMatrixInds field.
    muFirstSkinMat: Annotated[int, Field(c_uint32, 0xBC)]
    muLastSkinMat: Annotated[int, Field(c_uint32, 0xC0)]
    mfLodFade: Annotated[float, Field(c_float, 0xC4)]
    muLodLevel: Annotated[int, Field(c_uint32, 0xCC)]
    miGeometryBufferIndex: Annotated[int, Field(c_int32, 0xD0)]

    @static_function_hook("48 89 6C 24 ? 48 89 74 24 ? 57 41 56 41 57 48 83 EC ? 4C 8B F9 49 8B E8")
    @staticmethod
    def ParsingFunc(
        lAttributes: c_arg_p[basic.cTkDynamicArray[nmse.cTkSceneNodeAttributeData]],
        lpResourceDescriptor: c_arg_p[cTkResourceDescriptor],
        lxResourceFlags: Annotated[int, c_int32],
    ) -> Annotated[int, c_uint64]:  # cEgMeshNodeTemplate*
        ...

    @function_hook("48 89 5C 24 ? 57 48 83 EC ? 4C 8D 82")
    def cEgMeshNode(self, this: "c_arg_p[cEgMeshNode]", lMeshTpl: c_arg_p[cEgMeshNodeTemplate]): ...


class cEgRenderQueue(PartialStruct):
    pass


class cTkVertexBufferSlot(PartialStruct):
    # Assuming this hasn't changed since 4.13 other than the last 2 fields which can be seen in
    # cEgRenderer::cEgRenderer
    _total_size_ = 0x20
    muVertexBufferObject: Annotated[int, Field(c_uint32, 0x0)]
    muOffset: Annotated[int, Field(c_uint32, 0x4)]
    muStride: Annotated[int, Field(c_uint32, 0x8)]
    miLayoutElementCount: Annotated[int, Field(c_int32, 0xC)]
    mbIsDirty: Annotated[bool, Field(c_bool, 0x10)]
    miHash: Annotated[int, Field(c_uint64, 0x18)]


class cEgRBObjects_cTkBuffer(PartialStruct):
    _total_size_ = 0x90
    mObjects: Annotated[basic.TkStd.tk_vector[cTkBuffer], 0x0]
    mFreeList: Annotated[basic.TkStd.tk_vector[c_uint32], 0x10]
    mUsedBits: Annotated[basic.TkStd.tk_vector[c_uint64], 0x20]
    # _RTL_CRITICAL_SECTION mAllocCriticalSection
    mDebugName: Annotated[basic.cTkFixedString0x40, 0x58]


class cEgRendererBase(PartialStruct):
    mVertexBufferSlots: Annotated[tuple[cTkVertexBufferSlot, ...], Field(cTkVertexBufferSlot * 0x10, 0x8)]
    mBuffers: Annotated[cEgRBObjects_cTkBuffer, 0x208]

    @function_hook(
        "48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 48 89 7C 24 ? 41 56 48 83 EC ? 48 8B F9 49 8B E9 48 81 C1"
    )
    def CreateVertexBuffer(
        self,
        this: "c_arg_p[cEgRendererBase]",
        luSize: Annotated[int, c_int32],
        lpData: c_void_p,
        lVertexDecl: c_arg_p[cTkVertexLayoutRT],
        luVertexCount: Annotated[int, c_uint32],
        a6: Annotated[bool, c_bool],
        lbMappable: Annotated[bool, c_bool],
        lbPersistent: Annotated[bool, c_bool],
    ) -> Annotated[int, c_uint64]: ...

    @function_hook("44 89 44 24 ? 48 89 54 24 ? 48 89 4C 24 ? 53 55 56 57 41 55")
    def ApplyVertexLayout(
        self,
        this: "c_arg_p[cEgRendererBase]",
        lVertexLayout: c_arg_p[cTkVertexLayoutRT],
        lShader: c_uint64,  # cTkShader *
        lpRenderData: c_arg_p[cEgThreadableRenderCall],
        liSlot: Annotated[int, c_int32],
    ) -> c_char: ...


class cEgPipelineCommand(Structure):
    pass


class cEgRenderer(cEgRendererBase):
    _total_size_ = 0x14C90

    @static_function_hook("48 8B C4 44 89 40 ? 48 89 48 ? 55 53 41 56")
    @staticmethod
    def DrawMeshes(
        lRenderQueue: c_arg_p[cEgRenderQueueBuffer],
        lsShaderContext: c_arg_p[basic.TkID0x10],
        liShaderContextVariant: Annotated[int, c_uint32],
        a4: c_uint64,  # Not used?
        leOrder: Annotated[int, c_int32],  # Not used
        lbSinglePassStereo: Annotated[bool, c_bool],
        lFrustum: c_uint64,  # cEgFrustum *
        lpThreadRenderData: c_arg_p[cEgThreadableRenderCall],
    ): ...

    @static_function_hook("44 88 4C 24 ? 4C 89 44 24 ? 48 89 54 24 ? 48 89 4C 24 ? 55 53 56 57 41 54 41 57")
    @staticmethod
    def DrawRenderables(
        lRenderQueue: c_arg_p[cEgRenderQueue],
        lFrustum: c_uint64,  # cEgFrustum *
        lNodeType: c_arg_p[basic.TkID0x10],
        lsMaterialClass: Annotated[str, c_char_p],
        lsShaderContext: c_arg_p[basic.TkID0x10],
        liShaderContextVariant: Annotated[int, c_uint32],
        a7: c_uint64,
        leOrder: Annotated[int, c_int32],
        liRenderFromIndex: Annotated[int, c_uint32],
        liRenderToIndex: Annotated[int, c_uint32],
        lpThreadData: c_arg_p[cEgThreadableRenderCall],
        lbRenderStereo: Annotated[bool, c_bool],
        lbRenderStereoSinglePass: Annotated[bool, c_bool],
    ): ...

    @static_function_hook("48 8B C4 48 89 58 ? 44 89 40 ? 55 56 57 41 54 41 57")
    @staticmethod
    def SetupMeshMaterial(
        lpMaterialResource: c_arg_p[cEgMaterialResource],
        lShaderContext: c_void_p,  # const TkIDHashed<128> *
        liShaderContextVariant: Annotated[int, c_int32],  # GPU::eContextVariant
        lMeshRSTransform: c_arg_p[basic.cTkMatrix34],
        lMeshPrevRSTransform: c_arg_p[basic.cTkMatrix34],
        lViewMat: c_arg_p[basic.cTkMatrix44],
        lProjMat: c_arg_p[basic.cTkMatrix44],
        lViewProjMat: c_arg_p[basic.cTkMatrix44],
        mUserData: basic.Vector4f,  # TODO: See if this actually needs to be a pointer?
        lfFade: Annotated[float, c_float],
        a11: Annotated[int, c_int32],
        liLodIndex: Annotated[int, c_int32],
        a13: Annotated[int, c_int32],
        lpSkinMatrixRows: c_arg_p[basic.Vector4f],
        lpPrevSkinMatrixRows: c_arg_p[basic.Vector4f],
        liNumSkinMatrixRows: Annotated[int, c_int32],
        a17: c_void_p,  # unknown
        a18: Annotated[int, c_uint8],
        lbIsStereo: Annotated[bool, c_bool],
        lpThreadRenderData: c_arg_p[cEgThreadableRenderCall],
        lpShaderBinding: c_void_p,  # cEgShaderUniformBufferBinding *
    ) -> c_char: ...

    @static_function_hook("48 89 5C 24 ? 48 89 6C 24 ? 56 57 41 54 41 56 41 57 48 83 EC ? 49 8B F9")
    @staticmethod
    def SetupMeshGeometry(
        lu64Hash: c_uint64,
        lpMeshNode: c_arg_p[cEgMeshNode],
        lpGeometryResource: c_arg_p[cEgGeometryResource],
        lpRenderStateCache: c_arg_p[cTkRenderStateCache],
    ) -> Annotated[bool, c_bool]: ...

    @function_hook("4C 89 4C 24 ? 4C 89 44 24 ? 48 89 54 24 ? 48 89 4C 24 ? 55 56 41 54 41 55")
    def ExecutePipelineCommand(
        self,
        this: "c_arg_p[cEgRenderer]",
        lPipelineCommand: c_arg_p[cEgPipelineCommand],
        lpThreadRenderCall: c_arg_p[cEgThreadableRenderCall],
        lpcPipelineName: Annotated[str, c_char_p],
        lpcPipelineStageName: Annotated[str, c_char_p],
        lpFlowRunStack: c_void_p,  # cEgFlowRunStack *
        lpOutCommandIdx: c_arg_p[c_uint32],
        lpOutRenderStateCache: c_arg_p[cTkRenderStateCache],
    ) -> Annotated[int, c_uint64]: ...


class cEgStructureIndex(Structure):
    miNumChildren: int
    mbIsFirstChild: bool
    mParentHandle: basic.TkHandle
    miFirstChildIdx: int
    miPrevSiblingIdx: int
    miNextSiblingIdx: int

    _fields_ = [
        ("miNumChildren", c_uint32, 31),
        ("mbIsFirstChild", c_uint32, 1),
        ("mParentHandle", basic.TkHandle),
        ("miFirstChildIdx", c_int32),
        ("miPrevSiblingIdx", c_int32),
        ("miNextSiblingIdx", c_int32),
    ]


class cEgSceneNodeFlags(Structure):
    mbActive: bool
    mbRenderable: bool
    mbRenderableDescendents: bool
    mbShadowOnly: bool
    muShadowCascade: bool
    mbRemoved: bool
    mbShouldCull: bool
    mbInstance: bool
    mbSelfOrAncestorTransformDirty: bool
    mbSelfOrDescendentAABBDirty: bool
    mbUpdates: bool
    mbAsyncUpdateRequested: bool
    mbUpdatesAsync: bool
    # mbLodUpdatesRequested: bool

    # NOTE: This is the 4.13 representation and is no longer valid.
    _fields_ = [
        # bit      mask
        ("mbActive", c_uint8, 1),  # 0.0 -> & 0x1
        ("mbRenderable", c_uint8, 1),  # 0.1 -> & 0x2
        ("mbRenderableDescendents", c_uint8, 1),  # 0.2 -> & 0x4
        ("mbShadowOnly", c_uint8, 1),  # 0.3 -> & 0x8
        ("muShadowCascade", c_uint8, 1),  # 0.4 -> & 0x10
        ("mbRemoved", c_uint8, 1),  # 0.5 -> & 0x20
        ("mbShouldCull", c_uint8, 1),  # 0.6 -> & 0x40
        ("mbInstance", c_uint8, 1),  # 0.7 -> & 0x80
        ("unknown1_0", c_uint8, 1),  # 1.0 -> & 0x1
        ("unknown1_1", c_uint8, 1),  # 1.1 -> & 0x2
        ("unknown1_2", c_uint8, 1),  # 1.2 -> & 0x4
        # Found in cGcPlayerFreighterOwnership::ResetPlayerFreighterBase
        ("mbSelfOrAncestorTransformDirty", c_uint8, 1),  # 1.3 -> & 0x8
        # Found in cEgSceneNodeData::MarkSelfOrDescendentsAABBDirty
        ("mbSelfOrDescendentAABBDirty", c_uint8, 1),  # 1.4 -> & 0x10
        ("mbUpdates", c_uint8, 1),  # 1.5 -> & 0x20
        ("mbAsyncUpdateRequested", c_uint8, 1),  # 1.6 -> & 0x40
        ("mbUpdatesAsync", c_uint8, 1),  # 1.7 -> & 0x80
        # ("mbLodUpdatesRequested", c_uint8, 1),           # 1.8 -> & 0x20
    ]


class cEgSceneNodeData(PartialStruct):
    # These are found in a few Engine:: functions.
    mpRelativeTransformBuffer: Annotated[_Pointer[basic.cTkMatrix34], 0x48]
    mpPrevRelativeTransformBuffer: Annotated[_Pointer[basic.cTkMatrix34], 0x50]
    mpLocalBoundingBoxBuffer: Annotated[_Pointer[cEgBoundingBox], 0x58]
    mpAbsoluteTransformBuffer: Annotated[_Pointer[basic.cTkMatrix34], 0x60]
    mpStructureBuffer: Annotated[_Pointer[cEgStructureIndex], 0x70]
    # Found in cGcNGuiNodeInfo::Get just above the string " - Hidden"
    # It seems like there might be 2 flag buffers?!?
    mpFlagsBuffer: Annotated[_Pointer[cEgSceneNodeFlags], 0x80]
    mpSceneNodeBuffer: Annotated[_Pointer[_Pointer[cEgSceneNode]], 0x90]
    mpTypeBuffer: Annotated[_Pointer[c_uint8], 0xA0]
    mpLastMovedFrameBuffer: Annotated[_Pointer[c_int32], 0xD0]
    mpMaterialPtrBuffer: Annotated[_Pointer[c_void_p], 0xD8]
    mpIndextoHandleBuffer: Annotated[_Pointer[c_int32], 0xE0]
    mpHandleToIndexBuffer: Annotated[_Pointer[c_int32], 0xE8]
    mpSceneNodeHandleBuffer: Annotated[_Pointer[c_uint16], 0xF0]
    miCurFrame: Annotated[int, Field(c_int32, 0x240)]

    @function_hook("48 8B 81 ? ? ? ? 81 E2 ? ? ? ? 4C 8B C9")
    def SetRelativeTransform(
        self,
        this: "c_arg_p[cEgSceneNodeData]",
        lHandle: basic.TkHandle,
        lValue: c_arg_p[basic.cTkMatrix34],
    ): ...


class cEgSceneManager(PartialStruct):
    _total_size_ = 0x14460
    mData: Annotated[cEgSceneNodeData, 0x0]


class EgInstancedModelExtension:
    class cEgInstancedMeshNode(Structure):
        @static_function_hook("48 8B C4 44 89 40 ? 48 89 50 ? 48 89 48 ? 55 56 48 8D A8")
        @staticmethod
        def RenderAsync(
            lRenderQueue: c_void_p,  # cEgRenderQueueBuffer *
            lsShaderContext: c_arg_p[basic.TkID0x10],
            liShaderContextVariant: Annotated[int, c_int32],
            leOrder: Annotated[int, c_uint8],
            lbUseLightweightGeometry: Annotated[bool, c_bool],
            lbRenderStereo: Annotated[bool, c_bool],
            lpFrustum: c_void_p,  # const cEgFrustum *
            lpThreadRenderData: c_arg_p[cEgThreadableRenderCall],
        ): ...


class cTkModelResourceRenderer(PartialStruct):
    meSyncStage: Annotated[int, Field(c_int32, 0x498)]  # EModelResourceRendererSyncStage

    @function_hook("40 55 53 57 41 54 41 55 41 56 48 8D AC 24 ? ? ? ? 48 81 EC")
    def Update(
        self,
        this: "c_arg_p[cTkModelResourceRenderer]",
        lfTimeStep: Annotated[float, c_float],
        lbForceAnimUpdate: Annotated[bool, c_bool],
        a4: c_uint64,  # unknown
    ): ...


class cGcPhotoModeUI(Structure):
    @static_function_hook("48 89 4C 24 ? 55 53 48 8D AC 24 ? ? ? ? 48 81 EC ? ? ? ? 8B 49")
    @staticmethod
    def OnRenderScreenshotFinished(lpData: c_void_p):  # Unknown data type...
        ...


class cTkClock(PartialStruct):
    # This is unchanged since 4.13
    mu64StartTime: Annotated[int, Field(c_uint64, 0x0)]
    mu64CurrentTime: Annotated[int, Field(c_uint64, 0x8)]
    muLastWaitTicksFinish: Annotated[int, Field(c_uint64, 0x10)]
    mfTimeStep: Annotated[float, Field(c_float, 0x18)]
    mfTotalTime: Annotated[float, Field(c_float, 0x1C)]
    mfPrevTotalTime: Annotated[float, Field(c_float, 0x20)]
    mfSlowMotionFactor: Annotated[float, Field(c_float, 0x24)]
    muFrameCount: Annotated[int, Field(c_uint64, 0x28)]
    mbMinFrameTimeSynced: Annotated[bool, Field(c_bool, 0x30)]
    mbPaused: Annotated[bool, Field(c_bool, 0x31)]
    mbRealtime: Annotated[bool, Field(c_bool, 0x32)]

    @function_hook("40 53 48 83 EC ? 80 79 ? ? 48 8B D9 8B 05")
    def Update(self, this: "c_arg_p[cTkClock]"): ...


class cTkTimeManager(ContainerStruct):
    mLocalClock: Annotated[cTkClock, Pattern("48 8D 0D ? ? ? ? 40 88 3D ? ? ? ? C7 05")]
    mGlobalClock: Annotated[
        cTkClock,
        Pattern("48 8D 0D ? ? ? ? E8 ? ? ? ? B2 ? 48 8D 0D ? ? ? ? E8 ? ? ? ? 48 8D 0D ? ? ? ? 40 88 3D"),
    ]
    mRealtimeClock: Annotated[
        cTkClock,
        Pattern("48 8D 0D ? ? ? ? E8 ? ? ? ? 48 8D 0D ? ? ? ? 40 88 3D ? ? ? ? 89 3D"),
    ]


time_manager = cTkTimeManager()


class cTkMetaData(ContainerStruct):
    # The list of folders (starting with MODS/) which contain mods.
    # These are iterated over by the game whenever it loads some metadata files and the globals.
    mgModFolderList: Annotated[basic.TkStd.tk_vector[c_char_p], Pattern("48 8D 0D ? ? ? ? 41 8B 56")]


tkMetaData = cTkMetaData()


class cEgModules(ContainerStruct):
    # Found in cEgModules::Initialise
    mgpSceneManager: Annotated[
        c_arg_p[cEgSceneManager],
        Pattern(
            "48 89 05 ? ? ? ? E8 ? ? ? ? 48 39 3D ? ? ? ? 75 ? B9 ? ? ? ? E8 ? ? ? ? 48 85 C0 74 ? 48 89 78 "
            "? 40 88 78 ? 48 89 78 ? 40 88 78"
        ),
    ]
    mgpResourceManager: Annotated[
        c_arg_p[cTkResourceManager],
        Pattern(
            "48 89 05 ? ? ? ? 48 39 3D ? ? ? ? 75 ? B9 ? ? ? ? E8 ? ? ? ? 48 85 C0 74 ? 48 8B C8 E8 ? ? ? ? "
            "48 8B F8"
        ),
    ]
    mgpRenderer: Annotated[
        c_arg_p[cEgRenderer],
        Pattern("48 8B 1D ? ? ? ? FF 15 ? ? ? ? 0F 10 83 ? ? ? ? 48 8D 54 24"),
    ]
    # These are just globals, but we'll store them here for now.
    # Find this above cGcModManager::LoadModdedData into a function which takes a few constants
    gMemoryManager: Annotated[
        cTkMemoryManager, Pattern("48 8D 0D ? ? ? ? 48 8D 05 ? ? ? ? 48 89 44 24 ? E8 ? ? ? ? E8")
    ]
    gGameGui: Annotated[cGcNGuiGame, Pattern("48 8D 0D ? ? ? ? F3 0F 11 44 24 ? BA")]
    # Passed as an argument to cGcBaseBuildingManager::Update
    mBaseBuildingManager: Annotated[
        cGcBaseBuildingManager,
        Pattern("48 8D 0D ? ? ? ? E8 ? ? ? ? 48 8B 0D ? ? ? ? 0F 28 CF"),
    ]

    @static_function_hook("40 57 48 83 EC ? 33 FF 48 89 5C 24 ? 48 39 3D")
    @staticmethod
    def Initialise(): ...


engine_modules = cEgModules()


class cGcGalaxyVoxelCache(Structure):
    @function_hook("4C 8B DC 49 89 53 ? 55 57 41 54")
    def SpatialQueryFindNearestAlongDir(
        self,
        this: "c_arg_p[cGcGalaxyVoxelCache]",
        lFromGCoord: c_arg_p[cGcGalacticVoxelCoordinate],
        lvQueryStartPos: c_arg_p[basic.cTkVector3],
        lvQueryTraceDir: c_arg_p[basic.cTkVector3],
        lQueryResult: c_arg_p[SolarQueryResult],
    ) -> c_char: ...


class cGcGalaxyMap(Structure):
    class Data(PartialStruct):
        mVoxelCache: Annotated[cGcGalaxyVoxelCache, 0x50]
        mCurrentGalacticCoordinate: Annotated[cGcGalacticVoxelCoordinate, 0x1504]
        # Passed into SolarQueryResult::ComputeLightyearDistanceBetweenSolarSystems in
        # cGcGalaxyMap::Data::DoSolarPopup
        mInitialLocationAssignment: Annotated[SolarQueryResult, 0x1590]

        @function_hook(
            "40 55 53 41 54 48 8D AC 24 ? ? ? ? B8 ? ? ? ? E8 ? ? ? ? 48 2B E0 48 89 B4 24 ? ? ? ? 48 8B F1 "
            "48 8B 0D"
        )
        def RenderNVG(
            self,
            this: "c_arg_p[cGcGalaxyMap.Data]",
            a2: c_int64,  # cTkNGuiInput *
            a3: Annotated[bool, c_bool],
        ):
            pass

        @function_hook(
            "48 8B C4 48 89 58 ? 48 89 70 ? 55 57 41 54 41 55 41 56 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 44 0F "
            "B7 72"
        )
        def DoSolarPopup(
            self, this: "c_arg_p[cGcGalaxyMap.Data]", lQueryResult: c_arg_p[SolarQueryResult]
        ): ...

        @function_hook("40 55 53 56 57 41 57 48 8D AC 24 ? ? ? ? B8 ? ? ? ? E8 ? ? ? ? 48 2B E0 4C 89 A4 24")
        def Update(self, this: "c_arg_p[cGcGalaxyMap.Data]", lfTimeStep: Annotated[float, c_float]): ...


class cGcGalaxyMapUI(Structure):
    class SolarInfoPanel(Structure):
        @function_hook("48 89 4C 24 ? 55 53 41 55 41 56 48 8D AC 24 ? ? ? ? B8")
        def UpdatePanelUI(self, this: "c_arg_p[cGcGalaxyMapUI.SolarInfoPanel]"): ...


class cGcPlayerWanted(Structure):
    @function_hook("48 8B C4 F3 0F 11 50 ? 48 89 50 ? 55 53")
    def Update(
        self,
        this: "c_arg_p[cGcPlayerWanted]",
        lPlayerPos: c_arg_p[basic.cTkVector3],
        lfTimeStep: Annotated[float, c_float],
    ): ...
    @function_hook("4C 8B DC 49 89 5B ? 57 48 81 EC ? ? ? ? 33 FF 48 89 11")
    def Construct(
        self,
        this: "c_arg_p[cGcPlayerWanted]",
        lpPlayer: c_uint64,  # Pointer to cGcPlayerCommon
    ): ...
    @function_hook("48 89 5C 24 ? 48 89 6C 24 ? 48 89 74 24 ? 57 48 81 EC ? ? ? ? 48 63 F2")
    def SetWantedLevel(
        self,
        this: "c_arg_p[cGcPlayerWanted]",
        liLevel: Annotated[int, c_int16],
        lbForce: Annotated[bool, c_bool],
        lbSquadDefeated: Annotated[bool, c_bool],
    ):
        """Set the player wanted level to the specified `liLevel`. Can also be used to disable
        sentinels.
        """
        ...


class cGcFrontendPageClaimBase(Structure):
    @static_function_hook("48 89 5C 24 ? 48 89 54 24 ? 55 57 41 54")
    @staticmethod
    def DoBaseClaimOptions(
        lpPage: c_arg_p[cGcFrontendPage],
        lapResponses: c_uint64,  # std::array<cGcNGuiLayer *,5> *
        leBaseType: Annotated[int, c_uint32],
        lbInsideOtherBase: Annotated[bool, c_bool],
        luiLegacyBase: c_arg_p[c_uint16],
        a6: Annotated[bool, c_bool],
    ): ...


class cTkComponent(PartialStruct):
    _total_size_ = 0x30


class cGcSimpleInteractionComponent(cTkComponent):
    mpData: Annotated[_Pointer[nmse.cGcSimpleInteractionComponentData], 0x30]
    mfActionTimer: Annotated[float, Field(c_float, 0x4C)]

    @function_hook("48 8B C4 48 89 48 ? 55 41 56 48 8D A8 ? ? ? ? 48 81 EC ? ? ? ? 48 89 58 ? 4C 8B F1")
    def DoAction(self, this: "c_arg_p[cGcSimpleInteractionComponent]"): ...


class cGcHologramComponent(PartialStruct):
    # Found at the top of cGcHologramComponent::GetDesiredHologramResource
    mpData: Annotated[_Pointer[nmse.cGcHologramComponentData], 0x30]

    @function_hook("40 53 48 83 EC ? 80 B9 ? ? ? ? ? 48 8B DA 74 ? 8B 81")
    def GetDesiredHologramResource(
        self,
        this: "c_arg_p[cGcHologramComponent]",
        lResult: c_uint64,
    ) -> Annotated[int, c_uint64]: ...


class cGcPortalComponent(cTkComponent):
    class PersistentData(PartialStruct):
        # Looks the same as 4.13
        _total_size_ = 0x70
        mWorldMatrix: Annotated[basic.cTkMatrix34, 0x0]
        mUA: Annotated[int, Field(c_uint64, 0x40)]
        mTargetUA: Annotated[int, Field(c_uint64, 0x48)]
        mBuildingSeed: Annotated[basic.GcSeed, 0x50]
        mbActive: Annotated[bool, Field(c_bool, 0x60)]
        mbIsStoryPortal: Annotated[bool, Field(c_bool, 0x61)]
        mbIsActiveCommunityPortal: Annotated[bool, Field(c_bool, 0x62)]

    mpData: Annotated[_Pointer[nmse.cGcPortalComponentData], 0x30]
    mPortalData: Annotated[PersistentData, 0x40]

    @function_hook("40 53 48 83 EC ? 33 C0 66 C7 81 ? ? ? ? ? ? 48 89 81")
    def OnAttached(self, this: "c_arg_p[cGcPortalComponent]"): ...

    @function_hook("48 8B C4 55 56 48 8D 68 ? 48 81 EC ? ? ? ? 48 8B F1 48 89 58")
    def Prepare(self, this: "c_arg_p[cGcPortalComponent]"): ...

    @function_hook("40 55 41 56 48 8D 6C 24 ? 48 81 EC ? ? ? ? 80 B9")
    def WarpPlayer(self, this: "c_arg_p[cGcPortalComponent]"):
        """Warps the player to this cGcPortalComponent::PersistentData's mTargetUA,
        if mbActive is set to true.

        """
        ...


class cGcApplicationDeathState(Structure):
    @function_hook("48 89 4C 24 ? 55 53 57 41 54 41 55 41 56 41 57 48 8D AC 24 ? ? ? ? B8")
    def Update(self, this: "c_arg_p[cGcApplicationDeathState]", lfTimeStep: Annotated[float, c_float]): ...


class cGcUniverseDetailAddressCoderU64(Structure):
    @static_function_hook("48 8B C4 48 89 58 ? 57 48 81 EC ? ? ? ? 0F 10 12 49 8B D8")
    @staticmethod
    def Encode(
        lpPosition: c_arg_p[basic.cTkVector3],
        lpCameraDirection: c_arg_p[basic.cTkVector3],
        lResult: c_arg_p[c_uint64 * 2],
    ) -> Annotated[int, c_uint64]:
        """
        Converts a position and view vector into a size-2 uint64 array, which can be converted
        into a usable Hexadecimal String.

        Parameters
        ----------
        lpPosition
            A pointer to the Position Vector3f to encode.
        lpCameraDirection
            A pointer to the Camera View Vector3f to encode.
        lResult
            A size-2 uint64 array which holds both encoded parts of the UDA. This is empty when called.

        """
        ...

    @static_function_hook("48 8B C4 53 48 81 EC ? ? ? ? 0F 10 1A 0F 57 C9")
    @staticmethod
    def Decode(
        lValue: c_arg_p[c_uint64 * 2],
        lpPosition: c_arg_p[basic.cTkVector3],
        lpCameraDirection: c_arg_p[basic.cTkVector3],
    ):
        """
        Converts a size-2 uint64 array into a position and view vector.

        Parameters
        ----------
        lpPosition
            A pointer to the Position Vector3f to encode. This is an empty vector when called.
        lpCameraDirection
            A pointer to the Camera View Vector3f to encode. This is an empty vector when called.
        lValue
            A size-2 uint64 array which holds both encoded parts of the UDA.
        """

    ...


class cGcExplosion(PartialStruct):
    # Also found in cGcParticleManager::RetireEffect
    mAudioObject: Annotated[TkAudioObject, 0x410]
    mbIsPermanent: Annotated[bool, Field(c_bool, 0x49C)]
    mbRetired: Annotated[bool, Field(c_bool, 0x4A9)]


class EffectInstance(PartialStruct):
    # Found in cGcParticleManager::RetireEffect. Unchanged from 4.13
    mNodeHandle: Annotated[basic.TkHandle, 0x00]
    mpExplosion: Annotated[_Pointer[cGcExplosion], 0x08]
    mpExplosionData: Annotated[_Pointer[nmse.cGcExplosionData], 0x10]


class cGcParticleManager(Structure):
    @function_hook(
        "48 8B C4 48 89 58 ? 48 89 68 ? 48 89 70 ? 57 48 81 EC ? ? ? ? 41 0F 10 01 49 8B D9 49 8B F8 41 0F "
        "10 49 ? 48 8B EA 48 8B F1 0F 29 44 24 ? 41 0F 10 41 ? 0F 29 70 ? 0F 29 78 ? 66 0F 6F 3D ? ? ? ? 41 "
        "0F 59 79 ? 0F 11 40 ? 44 0F 29 40 ? 66 44 0F 6F 05 ? ? ? ? 0F 28 C7 0F 11 48 ? E8 ? ? ? ? 0F 57 C9 "
        "F3 0F 10 C8 0F 28 C7 0F C6 C7 ? F3 44 0F 10 C1 E8 ? ? ? ? 0F C6 FF ? 0F 28 F0 0F 28 C7 E8 ? ? ? ? "
        "44 8B 8E ? ? ? ? 4C 8B C7 66 0F 7E F0 48 8B D5 C6 44 24 ? ? 48 8B CE 66 44 0F C4 C0 ? C1 F8 ? 66 "
        "44 0F C4 C0 ? 66 0F 7E C0 0F 10 43 ? 66 44 0F C4 C0 ? C1 F8 ? 66 44 0F C4 C0 ? 48 8D 44 24 ? "
        "44 0F 59 05 ? ? ? ? 48 89 44 24 ? 41 0F 5C C0 44 0F 29 44 24 ? 0F 29 44 24 ? E8 ? ? ? ? 4C 8D "
        "9C 24 ? ? ? ? 48 8B C5 49 8B 5B ? 49 8B 6B ? 49 8B 73 ? 41 0F 28 73 ? 41 0F 28 7B ? 45 0F 28 43 ? "
        "49 8B E3 5F C3 40 53"
    )
    def AddPermanentEffect(
        self,
        this: "c_arg_p[cGcParticleManager]",
        result: c_arg_p[EffectInstance],
        lExplosionID: c_arg_p[basic.TkID0x10],
        lStartMatrix: c_arg_p[basic.cTkMatrix34],
    ) -> Annotated[int, c_uint64]:  # Pointer to EffectInstance
        """Enqueue a Permanent Particle Effect by lExplosionID at position lStartMatrix.

        Parameters
        ----------
        lExplosionID
            The actual TkID0x10 for the effect, defined in METADATA/EFFECTS/*EFFECTS.MBIN

        Returns
        -------
        c_uint64
            A Pointer to the EffectInstance added. Must be mapped using map_struct() to the correct type.

        """
        ...

    @function_hook("4C 8B DC 49 89 5B ? 57 48 81 EC ? ? ? ? 48 8B 84 24 ? ? ? ? 48 8B DA 41 0F 10 00")
    def AddEffect_Internal(
        self,
        this: "c_arg_p[cGcParticleManager]",
        result: c_arg_p[EffectInstance],
        lExplosionID: c_arg_p[basic.TkID0x10],
        lParentNode: basic.TkHandle,
        lStartMatrix: c_arg_p[basic.cTkMatrix34],
        lbPermanent: Annotated[bool, c_bool],
    ) -> Annotated[int, c_uint64]:  # Pointer to EffectInstance
        """Enqueue a Particle Effect by lExplosionID and lParentNode at position lStartMatrix.

        Parameters
        ----------
        lParentNode
            A TkHandle for the actual effect .MBIN file
        lExplosionID
            The actual TkID0x10 for the effect, defined in METADATA/EFFECTS/*EFFECTS.MBIN

        Returns
        -------
        c_uint64
            A Pointer to the EffectInstance added. Must be mapped using map_struct() to the correct type.

        """

        ...

    @function_hook("40 53 48 83 EC ? 8B 02 48 8B DA")
    def RetireEffect(
        self,
        this: "c_arg_p[cGcParticleManager]",
        lEffect: c_arg_p[EffectInstance],
    ) -> Annotated[bool, c_bool]:
        """Ease out and retire an active Particle Effect by its EffectInstance."""
        ...

    @function_hook("48 89 5C 24 ? 57 48 81 EC ? ? ? ? 44 8B C2")
    def RetireEffectsAndDestroyNodeOnCompletion(
        self, this: "c_arg_p[cGcParticleManager]", lNode: basic.TkHandle
    ):
        """Ease out and retire an active Particle Effect by its Handle. Also destroys the engine node
        post-completion.

        Parameters
        ----------
        lNode
            a TkHandle for this particle's EffectInstance, NOT it's file.


        """
        ...


class cTkMetaDataManager(Structure):
    @static_function_hook(
        "48 83 EC ? 65 48 8B 04 25 ? ? ? ? B9 ? ? ? ? 48 8B 00 8B 04 01 39 05 ? ? ? ? 7F ? 48 8D 05 ? ? ? ? "
        "48 83 C4 ? C3 48 8D 0D ? ? ? ? E8 ? ? ? ? 83 3D ? ? ? ? ? 75 ? 33 C0 48 8D 0D ? ? ? ? 48 89 05"
    )
    @staticmethod
    def GetInstance() -> Annotated[int, c_uint64]: ...

    @function_hook("48 89 5C 24 ? 56 48 83 EC ? 33 DB 48 8B F1 39 59")
    def ReloadGlobals(self, this: "c_arg_p[cTkMetaDataManager]"): ...


class cGcTerrainEditMenu(Structure):
    @function_hook("48 8B C4 4C 89 40 ? 48 89 48 ? 55 53 56 57 41 56")
    def Update(
        self,
        this: "c_arg_p[cGcTerrainEditMenu]",
        lfTimeStep: Annotated[float, c_float],
        lOutUpdatedRenderState: c_arg_p[QuickMenuRenderState],
    ): ...


class cGcPlayerWeaponWheel(PartialStruct):
    mIsTouchOnlyInterface: Annotated[bool, Field(c_bool, 0x7D)]

    @function_hook("40 57 48 81 EC ? ? ? ? 83 79 ? ? 48 8B F9 75")
    def Open(self, this: "c_arg_p[cGcPlayerWeaponWheel]"): ...

    @function_hook("40 57 41 54 48 83 EC ? 0F 29 74 24")
    def UpdateInternal(
        self,
        this: "c_arg_p[cGcPlayerWeaponWheel]",
        a2: c_uint64,
        a3: c_uint64,  # This or the one above is cGcPlayerWeaponWheel::sButtonInput
    ) -> Annotated[int, c_uint32]:
        """Internal update call for the weapon wheel. Return value is used for something."""
        ...

    @function_hook("48 8B C4 F3 0F 11 50 ? 48 89 50 ? 55 41 54")
    def RenderAt(
        self,
        this: "c_arg_p[cGcPlayerWeaponWheel]",
        lPosition: c_arg_p[basic.Vector2f],
        a3: Annotated[float, c_float],
    ): ...


class cGcAudioManager(cTkAudioManager):
    mManagerAudioObject: Annotated[TkAudioObject, 0x448]
    mManagerAudioObjectField3D: Annotated[TkAudioObject, 0x450]
    mGameLaunchMusicAudioObject: Annotated[TkAudioObject, 0x458]
    mFreighterAmbienceAudioObject: Annotated[TkAudioObject, 0x460]
    mFrigateAmbienceAudioObject: Annotated[TkAudioObject, 0x480]
    mSettlementAmbienceAudioObject: Annotated[TkAudioObject, 0x490]
    mUIAudioObject: Annotated[TkAudioObject, 0x498]

    @function_hook("48 8B C4 48 81 EC ? ? ? ? 48 89 58 ? 48 89 68 ? 33 ED")
    def Construct(self, this: "c_arg_p[cGcAudioManager]"): ...


# Dummy values to copy and paste to make adding new things quicker...
# class name(Structure):
#     @function_hook("")
#     def method(self, this: "c_arg_p[name]"):
#         ...
